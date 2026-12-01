#!/bin/bash

DESKTOP_PATH=$(xdg-user-dir DESKTOP)

sudo rsync -vau micesttm/Icons/MiceStTM.desktop $DESKTOP_PATH/ 
sudo rsync -vau micesttm /opt/
rsync -avu home/. $HOME/; echo 'Ready!!!'


sudo apt update

sudo apt install -y \
    python3-pip \
    python3-gi \
    python3-gi-cairo \
    gir1.2-gtk-3.0 \
    python3-numpy \
    python3-opencv \
    python3-pyaudio \
    wmctrl \
    tesseract-ocr \
    tesseract-ocr-deu \
    libtesseract-dev \
    mplayer \
    mpv \
    xsel \
    pulseaudio-utils \
    alsa-utils \
    polkitd \
    gstreamer1.0-plugins-bad \
    compton
    python3-tk \
    python3-pil.imagetk \
    mate-control-center \
    mate-media mate-utils 
    xdotool wmctrl \
    scrot \
    orca \
    dconf-cli

sudo apt install -y gambas3-runtime gambas3-gb-util gambas3-gb-settings gambas3-gb-gtk3-x11 gambas3-gb-gtk3 gambas3-gb-gui gambas3-gb-form



pip3 install --break-system-packages \
    pyperclip \
    vosk \
    sounddevice \
    scipy \
    pytesseract \
    Pillow \
    watchdog \
    langdetect \
    piper-tts \
    pynput \
    pyautogui \
    pyscreenshot \
    speechrecognition \
    pathvalidate

pip3 install --upgrade opencv-python --break-system-packages


if ! grep -qF 'export PATH="$HOME/.local/bin:$PATH"' ~/.bashrc; then
    echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc
fi

export PATH="$HOME/.local/bin:$PATH"


if [ -f "settings.py" ]; then
    echo "Start install.py..."
    python3 settings.py
else
    echo "Error! settings.py was not found!"
fi

bash create-desktopfile.sh
mkdir $HOME/MiceStTM/letter
ln -s $HOME/.config/micesttm DESKTOP_PATH

