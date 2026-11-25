"""Live end-to-end check: microphone-equivalent WAV -> whisper.cpp -> Ollama.

    .\\.venv\\Scripts\\python.exe scripts/live_stt_check.py

Requires a running backend with NAI_AI_PROVIDER=ollama and
NAI_STT_PROVIDER=whisper_cpp. Results are written to reports/live_stt.json.
Credentials, tokens, and audio bytes are never written to the report.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
import uuid
import wave
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parents[1]
SYNTHESIZER = ROOT / "scripts" / "synthesize_speech.ps1"
REPORT = ROOT / "reports" / "live_stt.json"
QUESTION = "What is the capital of France?"


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def check(name: str, condition: bool, detail: str) -> dict[str, Any]:
    return {"check": name, "passed": bool(condition), "detail": detail}


def synthesize(text: str, output: Path) -> None:
    subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(SYNTHESIZER),
            "-Text",
            text,
            "-OutputPath",
            str(output),
        ],
        check=True,
        capture_output=True,
        timeout=90,
    )


def make_silence(output: Path, seconds: int = 2) -> None:
    with wave.open(str(output), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(16_000)
        wav.writeframes(b"\x00\x00" * 16_000 * seconds)


def register(client: httpx.Client, name: str) -> tuple[str, str]:
    email = f"live-stt-{name}-{uuid.uuid4().hex[:8]}@example.test"
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "a-long-live-test-password",
            "display_name": name,
        },
    )
    if response.status_code != 201:
        raise RuntimeError(f"registration failed: HTTP {response.status_code} {response.text[:200]}")
    return email, response.json()["access_token"]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api-base", default="http://127.0.0.1:8000")
    args = parser.parse_args()
    api = args.api_base.rstrip("/")
    results: list[dict[str, Any]] = []

    timeout = httpx.Timeout(900, connect=5)
    with tempfile.TemporaryDirectory(prefix="nai-live-stt-") as raw_dir:
        temp = Path(raw_dir)
        question_wav = temp / "question.wav"
        silence_wav = temp / "silence.wav"
        synthesize(QUESTION, question_wav)
        audio = question_wav.read_bytes()
        make_silence(silence_wav)

        with httpx.Client(base_url=api, timeout=timeout) as user1, httpx.Client(
            base_url=api, timeout=timeout
        ) as user2:
            stt_health = user1.get("/api/v1/health/stt")
            health_body = stt_health.json() if stt_health.status_code == 200 else {}
            results.append(
                check(
                    "stt_health_uses_real_whisper",
                    stt_health.status_code == 200
                    and health_body.get("provider") == "whisper_cpp"
                    and health_body.get("available") is True,
                    f"provider={health_body.get('provider')} "
                    f"available={health_body.get('available')} model={health_body.get('model')}",
                )
            )

            ai_health = user1.get("/api/v1/health/ai")
            ai_body = ai_health.json() if ai_health.status_code == 200 else {}
            results.append(
                check(
                    "ai_provider_is_ollama",
                    ai_body.get("provider") == "ollama" and ai_body.get("available") is True,
                    f"provider={ai_body.get('provider')} model={ai_body.get('model')}",
                )
            )

            anonymous = httpx.Client(base_url=api, timeout=timeout).post(
                "/api/v1/speech/transcribe",
                files={"audio": ("question.wav", audio, "audio/wav")},
            )
            results.append(
                check(
                    "transcription_requires_authentication",
                    anonymous.status_code == 401,
                    f"HTTP {anonymous.status_code}",
                )
            )

            _email1, token1 = register(user1, "Primary")
            headers1 = auth_headers(token1)
            transcribed = user1.post(
                "/api/v1/speech/transcribe",
                headers=headers1,
                files={"audio": ("question.wav", audio, "audio/wav")},
            )
            transcript_body = transcribed.json() if transcribed.status_code == 200 else {}
            transcript = str(transcript_body.get("text", ""))
            results.append(
                check(
                    "real_whisper_transcribes_english_question",
                    transcribed.status_code == 200
                    and transcript_body.get("provider") == "whisper_cpp"
                    and "capital" in transcript.lower()
                    and "france" in transcript.lower(),
                    f"HTTP {transcribed.status_code}; transcript={transcript[:160]!r}; "
                    f"rtf={transcript_body.get('real_time_factor')}",
                )
            )

            chat = user1.post(
                "/api/v1/chat",
                headers=headers1,
                json={"message": transcript or QUESTION},
            )
            chat_body = chat.json() if chat.status_code == 200 else {}
            answer = str(chat_body.get("content", ""))
            results.append(
                check(
                    "transcript_drives_real_ollama_answer",
                    chat.status_code == 200
                    and chat_body.get("provider") == "ollama"
                    and len(answer.strip()) > 10
                    and "paris" in answer.lower(),
                    f"HTTP {chat.status_code}; answer_chars={len(answer)}; "
                    f"answer_fragment={answer[:120]!r}",
                )
            )

            invalid = user1.post(
                "/api/v1/speech/transcribe",
                headers=headers1,
                files={"audio": ("broken.wav", b"RIFF-not-a-wav", "audio/wav")},
            )
            results.append(
                check(
                    "malformed_audio_rejected",
                    invalid.status_code in {415, 422},
                    f"HTTP {invalid.status_code}",
                )
            )

            truncated = user1.post(
                "/api/v1/speech/transcribe",
                headers=headers1,
                files={"audio": ("truncated.wav", audio[: len(audio) // 2], "audio/wav")},
            )
            results.append(
                check(
                    "interrupted_upload_rejected",
                    truncated.status_code in {413, 415, 422},
                    f"HTTP {truncated.status_code}",
                )
            )

            silence = user1.post(
                "/api/v1/speech/transcribe",
                headers=headers1,
                files={"audio": ("silence.wav", silence_wav.read_bytes(), "audio/wav")},
            )
            silence_text = silence.json().get("text", "") if silence.status_code == 200 else ""
            results.append(
                check(
                    "silence_handled_without_error",
                    silence.status_code == 200 and len(silence_text) < 40,
                    f"HTTP {silence.status_code}; transcript={silence_text[:60]!r}",
                )
            )

            _email2, token2 = register(user2, "Second")
            headers2 = auth_headers(token2)
            second = user2.post(
                "/api/v1/speech/transcribe",
                headers=headers2,
                files={"audio": ("question.wav", audio, "audio/wav")},
            )
            results.append(
                check(
                    "second_user_can_transcribe_independently",
                    second.status_code == 200 and second.json().get("provider") == "whisper_cpp",
                    f"HTTP {second.status_code}",
                )
            )
            conversation_id = chat_body.get("conversation_id")
            if conversation_id:
                cross_user = user2.get(f"/api/v1/conversations/{conversation_id}/messages")
                results.append(
                    check(
                        "conversation_isolation_after_voice_flow",
                        cross_user.status_code == 404,
                        f"HTTP {cross_user.status_code}",
                    )
                )

    data_dir = ROOT / "data"
    retained_wavs = list(data_dir.glob("*.wav")) if data_dir.exists() else []
    results.append(
        check(
            "no_raw_audio_retained",
            not retained_wavs,
            f"wav_files_in_data={len(retained_wavs)}",
        )
    )

    passed = sum(1 for item in results if item["passed"])
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "api_base": api,
        "question": QUESTION,
        "passed": passed,
        "failed": len(results) - passed,
        "checks": results,
        "note": "Speech fixtures were synthesized locally; no microphone or external API was used.",
    }
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    for item in results:
        print(f"{'PASS' if item['passed'] else 'FAIL'} {item['check']}: {item['detail']}")
    print(f"{passed}/{len(results)} passed; report={REPORT.relative_to(ROOT)}")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
