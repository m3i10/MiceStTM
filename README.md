# MiceStTM – Voice Control for Accessibility on Linux
**MiceStTM** (Speech to Text Macro) is an accessibility solution based on MX Linux, designed to improve accessibility in the Linux environment. Using the Cinnamon desktop environment, the system enables comprehensive control of the PC and home automation devices via voice commands and audio feedback.

## 📥 Installation & Download

- **Complete ISO Image:** An optimized, ready-to-use image (based on MX Linux) is available on [SourceForge](https://sourceforge.net/projects/micesttm-mx-voice-control/).
- **Update Service:** The files in this GitHub repository can be used to update an existing installation.

> **Note:** The ISO is currently optimized for the **X11 window system** and German language
> the GitHub installation is optimized for **Ubuntu MATE**.

The language can be selected during installation. The appropriate language models for speech recognition (input) and text-to-speech (output) will then be downloaded and installed automatically.

The `micesttm.ini` configuration file will also be translated into the selected language. Please note that this automatic translation may occasionally result in translation errors.

### New: Installation and Updates

To install the speech recognition system, simply run:

```bash
wget https://github.com/m3i10/MiceStTM/archive/refs/heads/main.zip
unzip main.zip
cd MiceStTM-main
chmod +x install.sh
./install.sh
```

Warning:

Before installing or applying an update, make sure to back up your existing macros.

You can find them here:

bash

```bash
/home/yourusername/.config/micesttm/macros
```

**Update:** Running `update.sh` only updates the main applications located in `/opt/micesttm`. All other files and configurations remain unchanged.

## 🎙️ Speech Recognition (Engines)

MiceStTM offers two different approaches to speech recognition:

1. Local (Vosk): (`/opt/micesttm/speechrecognition/mice_sttm.py`) All processing takes place locally on your system, completely offline. No data is transmitted over the internet. This version also supports a dictation function.
2. Cloud-based (Google): (`/opt/micesttm/speechrecognition/mice_sttm-google.py`) Audio recordings are only sent to Google for analysis after the trigger word has been detected. This version offers higher recognition accuracy but does not support dictation.

## ✨ Key Features & Accessibility

- Custom Configuration: Easy configuration of voice commands and home automation.
- Automatic Microphone Level Adjustment for optimal audio levels (commands can be recognized from distances of up to 3 meters; manual adjustment may be required).
- Navigation & Visual Assistance:
  - On-screen grid for precise mouse control.
  - Window color inversion via voice command ("Invert window") or keyboard shortcut (`Super+I`).
  - Mouse highlighting between predefined points.
- OCR & Text-to-Speech:
  - Read letters aloud using a scanner ("Read letter aloud").
  - Monitor the `~/MiceStTM/read_aloud` directory (text and images are automatically read and announced).
  - Read aloud the clipboard contents or selected text.

## 🛠️ Configuration & Customization

The system is designed to make porting to other languages relatively straightforward (currently: German).

- Wake Word: By default, the system responds to "Computer". This can be customized in `~/.config/micesttm/micesttm.ini`.
- Home Automation: Supports Tasmota, Shelly, and other protocols via HTTP/Curl.
- Macros: More than 170 predefined commands are available in `~/.config/micesttm/macros/de/macro`.

### Example Macro (Syntax)

yaml

```yaml
category: Shelly Lampe
comment: Control Shelly device
trigger: (Decke.*) für (ein.*|an.*)
terminal_command: curl "http://123.456.789.12.12/relay/0?turn=on&timer={last_spoken_number}"
tts: The ceiling light has been switched on for {last_spoken_number} seconds.
```

## 🗣️ Example Voice Commands

- "Computer, what time is it?"
- "Send a message to Peter" (Opens Signal/Telegram, selects the contact, and waits for text input).
- "Computer, write 'This is my text period'" (Produces: `this is my text.`).
- "Computer, move mouse 20 to the left" or "Press the Delete key 20 times".

## 🤝 Contributions & Contact

This is a one-person project. Feedback, bug reports, and enhancements are explicitly welcome\!

"Feel free to fork this project and submit pull requests. Contributions are always welcome\!"

# ⚠️ Important Notice Regarding Usage and Project Status

> Disclaimer: Use of this software is entirely at your own risk.

Please consider the following information before using this repository:

- Project Origin: This software was originally developed as a personal accessibility aid for a blind friend.
- AI Assistance: Parts of the source code were generated or optimized with the assistance of Artificial Intelligence (AI).
- Testing Status & Documentation: Since I personally use speech recognition only for very specific home automation applications and have not yet received any external feedback, the software has not been fully tested due to time constraints. Therefore, bugs and errors cannot be ruled out. The documentation may also be incomplete or may differ from the actual implementation in the code.
- Project Status: This project is no longer under active development, and I will not be continuing its development.

```
```
