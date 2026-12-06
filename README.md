<div align="center">

# 🎙️ Urdu Voice Agent

**Mumtaz Ali**

[![GitHub](https://img.shields.io/badge/GitHub-engrmumtazali0112-181717?style=for-the-badge&logo=github)](https://github.com/engrmumtazali0112)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-Mumtaz_Ali-0A66C2?style=for-the-badge&logo=linkedin)](https://linkedin.com/in/mumtazali)
[![Email](https://img.shields.io/badge/Email-engrmumtazali0112@gmail.com-EA4335?style=for-the-badge&logo=gmail)](mailto:engrmumtazali0112@gmail.com)

**A phone receptionist that speaks Urdu.**
Call the number, and *Mumtaz Ali* answers, checks which times are free and books an appointment for you, all in natural conversation.

<br>

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=flat-square&logo=python&logoColor=white)
![Pipecat](https://img.shields.io/badge/Pipecat-1.17.0-6C47FF?style=flat-square)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)
![OpenAI](https://img.shields.io/badge/OpenAI-LLM-412991?style=flat-square&logo=openai&logoColor=white)
![Soniox](https://img.shields.io/badge/Soniox-STT_%2B_TTS-000000?style=flat-square)
![Telnyx](https://img.shields.io/badge/Telnyx-Telephony-00C08B?style=flat-square)
![WebRTC](https://img.shields.io/badge/WebRTC-Browser_Demo-333333?style=flat-square&logo=webrtc&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-yellow?style=flat-square)

</div>

---

## 📖 Overview

It's a small, working starting point for **real-time voice agents over the phone**: telephony, speech-to-text, an LLM that calls tools, and text-to-speech, streaming end to end. The demo books appointments for a fictional clinic in Karachi, but the same setup works for order confirmations, reminders, lead qualification or support lines.

<div align="center">

![Booking an appointment with Mumtaz Ali in the browser demo](docs/demo.gif)

</div>

```
Caller:      Assalam-o-alaikum, kal dentist ka appointment mil sakta hai?
Mumtaz Ali:  Ji bilkul. Kal subah gyarah baje, saarhe gyarah ya dopehar teen baje free hai. Kaun sa time theek rahega?
Caller:      Gyarah baje.
Mumtaz Ali:  Theek hai. Aap ka naam?
Caller:      Ali.
Mumtaz Ali:  Ali sahab, kal gyarah baje dental check-up. Confirm kar doon?
Caller:      Haan.
Mumtaz Ali:  Ho gaya. Kal gyarah baje aap ka appointment confirm hai. Aur kuch?
```

## ✨ Features

- 🇵🇰 **Urdu and English** speech recognition and natural Urdu speech output
- 🗣️ **Interruptible**: callers can cut Mumtaz Ali off mid-sentence, just like a real call
- 🛠️ **Tool-calling LLM** that never invents free slots; it asks the appointment book
- 🌐 **Browser demo** with a live transcript, English translations and booking cards
- ☎️ **Real phone calls** through Telnyx and a FastAPI WebSocket server
- 🧪 **Tests** for booking rules and tool handlers that need no API keys

## 🧠 How it works

```mermaid
flowchart LR
    phone((Caller)) <--> telnyx[Telnyx]
    telnyx <-- audio over WebSocket --> server[FastAPI server]
    subgraph pipeline [Pipecat pipeline]
        stt[Soniox speech-to-text] --> llm[OpenAI LLM + tools] --> tts[Soniox text-to-speech]
    end
    server <--> pipeline
    llm <--> book[(Appointment book)]
```

1. A call comes in to your Telnyx number. Telnyx asks `/texml` what to do, and the reply tells it to stream the call audio to `/ws`.
2. [Pipecat](https://github.com/pipecat-ai/pipecat) runs the conversation: voice activity detection decides when the caller has finished speaking, Soniox transcribes Urdu (and English), the LLM decides what to say, and Soniox speaks the reply.
3. The LLM has three tools: `check_availability`, `book_appointment` and `end_call`. It never invents free slots; it asks the appointment book.

Callers can interrupt Mumtaz Ali mid-sentence, just like a real call.

## 🚀 Running it

You'll need Python 3.11+, and accounts with [Soniox](https://soniox.com) and [OpenAI](https://platform.openai.com). [Telnyx](https://telnyx.com) is only needed for real phone calls.

**Linux / macOS**

```bash
git clone https://github.com/engrmumtazali0112/urdu-voice-agent.git
cd urdu-voice-agent
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then add your keys
```

**Windows (PowerShell)**

```powershell
git clone https://github.com/engrmumtazali0112/urdu-voice-agent.git
cd urdu-voice-agent
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env   # then add your keys
```

### 🔑 Environment variables

| Variable | Required | Purpose |
|---|---|---|
| `SONIOX_API_KEY` | ✅ | Urdu speech-to-text and text-to-speech |
| `OPENAI_API_KEY` | ✅ | The LLM that runs the conversation |
| `OPENAI_MODEL` | optional | Defaults to `gpt-4.1-mini` |
| `SONIOX_VOICE` | optional | A Soniox voice name or cloned voice ID |
| `TELNYX_API_KEY` | phone only | Used to hang up the call when the conversation ends |
| `PUBLIC_HOST` | optional | Your public hostname, if it differs from the request's Host header |
| `PORT` | optional | Phone server port (default `8765`) |

### 🌐 In the browser

```bash
python local.py
```

Open http://localhost:7860, press **Call** and start talking. Same agent, same voice, no phone line. The page shows a live transcript with English translations and a card when an appointment is booked.

### ☎️ Over the phone

```bash
python server.py
```

The server listens on port 8765. Telnyx needs to reach it over the internet, so for local testing open a tunnel:

```bash
cloudflared tunnel --url http://localhost:8765
# or: ngrok http 8765
```

Then in the Telnyx portal:

1. Buy a phone number.
2. Create a **TeXML Application** and set its voice URL to `https://<your-tunnel-host>/texml` (POST).
3. Assign the number to that application.

Call the number and Mumtaz Ali picks up.

## 🎛️ Making it yours

| Change | Where |
|---|---|
| Business name, persona, rules, greeting | `agent/prompt.py` |
| Opening hours, slot length, services | `agent/booking.py` |
| Storage (Google Calendar, Postgres, your CRM) | replace `AppointmentBook` in `agent/booking.py` |
| New abilities (reschedule, cancel, SMS confirmation) | add a tool in `agent/tools.py` |
| Voice, model, language | `.env` and `agent/bot.py` |

> [!NOTE]
> The appointment book lives in memory, so bookings reset when the server restarts. That keeps the demo dependency-free; plug in real storage before using it with customers.

## 🧪 Tests

```bash
pytest
```

The tests cover the booking rules and the tool handlers without needing any API keys.

## 🗂️ Project layout

```
server.py          HTTP + WebSocket entry point for Telnyx
local.py           talk to the agent from the browser
web/               the browser call page
agent/captions.py  live transcript and translations for the call page
agent/bot.py       the Pipecat pipeline
agent/tools.py     tools the LLM can call
agent/booking.py   appointment rules and storage
agent/prompt.py    receptionist persona and instructions
tests/             booking and tool tests
```

## 🛠️ Troubleshooting

- **`ZoneInfoNotFoundError: No time zone found with key Asia/Karachi`** (Windows): run `pip install tzdata`. It is already listed in `requirements.txt`.
- **PowerShell blocks venv activation**: run `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned` once.
- **`KeyError: 'OPENAI_API_KEY'`** or similar: fill in your keys in `.env` and restart the server.

## 📄 License

Released under the [MIT License](LICENSE).

## 🙏 Acknowledgements

Built on the original [urdu-voice-agent](https://github.com/Saad-Umar/urdu-voice-agent) by Saad Umar, and powered by [Pipecat](https://github.com/pipecat-ai/pipecat), [Soniox](https://soniox.com), [OpenAI](https://platform.openai.com) and [Telnyx](https://telnyx.com).

<br/>
<div align="center">
  <b>Connect with me:</b><br><br>
  <a href="https://github.com/engrmumtazali0112">
    <img src="https://img.shields.io/badge/GitHub-engrmumtazali0112-181717?style=for-the-badge&logo=github" alt="GitHub">
  </a>
  <a href="https://linkedin.com/in/mumtazali">
    <img src="https://img.shields.io/badge/LinkedIn-Mumtaz_Ali-0A66C2?style=for-the-badge&logo=linkedin" alt="LinkedIn">
  </a>
  <a href="mailto:engrmumtazali0112@gmail.com">
    <img src="https://img.shields.io/badge/Email-engrmumtazali0112@gmail.com-EA4335?style=for-the-badge&logo=gmail" alt="Email">
  </a>
</div>
