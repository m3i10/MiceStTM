#!/usr/bin/env python3
# -*- coding: utf-8 -*-

# MiceStTM Installer
# GTK3 multilingual installer for Vosk and Piper
# Speech Recognition and Text-to-Speech
# This installer was developed entirely using GPT-5. This also includes `Install-help.py`.

import gi
gi.require_version("Gtk", "3.0")

from gi.repository import Gtk, GLib

import os
import re
import sys
import json
import locale
import shutil
import hashlib
import threading
import subprocess
import urllib.request
import zipfile
import time
from html.parser import HTMLParser


# --------------------------------------------------
# Configuration
# --------------------------------------------------

VOSK_URL = "https://alphacephei.com/vosk/models"

PIPER_JSON_URL = (
    "https://huggingface.co/rhasspy/piper-voices/"
    "resolve/main/voices.json"
)

PIPER_BASE_URL = (
    "https://huggingface.co/rhasspy/piper-voices/resolve/main/"
)

MODEL_DIR = "/opt/micesttm/model"
VOICE_DIR = "/opt/micesttm/voice"

APPLICATION_PATH = (
    "/opt/micesttm/speechrecognition/mice_sttm.py"
)

WINDOW_TITLE = "MiceStTM Installer"

CONFIG_PATH = os.path.expanduser(
    "~/.config/micesttm/micesttm.ini"
)


# --------------------------------------------------
# Temporary model directories
# --------------------------------------------------

# Vosk models are stored directly in /tmp/vosk
# Piper models are stored directly in /tmp/piper
#
# These directories are intentionally NOT deleted
# when the installer closes.

VOSK_CACHE = "/tmp/vosk"
PIPER_CACHE = "/tmp/piper"

os.makedirs(VOSK_CACHE, exist_ok=True)
os.makedirs(PIPER_CACHE, exist_ok=True)



# --------------------------------------------------
# Configuration management
# --------------------------------------------------

import configparser


def load_config():

    config = configparser.ConfigParser(
        interpolation=None
    )

    config.optionxform = str

    if os.path.isfile(CONFIG_PATH):
        config.read(
            CONFIG_PATH,
            encoding="utf-8"
        )

    return config


def save_config(config):

    config_dir = os.path.dirname(CONFIG_PATH)

    os.makedirs(
        config_dir,
        exist_ok=True
    )

    temporary = CONFIG_PATH + ".tmp"

    with open(
        temporary,
        "w",
        encoding="utf-8"
    ) as file:

        config.write(file)

    os.replace(
        temporary,
        CONFIG_PATH
    )


def get_config_value(config, section, key, default=""):

    if config.has_option(section, key):
        return config.get(section, key)

    return default


def set_config_value(config, section, key, value):

    if not config.has_section(section):
        config.add_section(section)

    config.set(
        section,
        key,
        str(value)
    )


def expand_config_path(path):

    return os.path.expandvars(
        os.path.expanduser(path)
    )


def make_config_path(path):

    home = os.path.expanduser("~")
    absolute = os.path.abspath(path)

    if absolute == home:
        return "$HOME"

    if absolute.startswith(home + os.sep):
        return "$HOME" + absolute[len(home):]

    return absolute




# --------------------------------------------------
# Console output
# --------------------------------------------------

def log(message):

    print(
        f"[MiceStTM Installer] {message}",
        flush=True
    )


# --------------------------------------------------
# HTTP helper
# --------------------------------------------------

def fetch_url(url):

    log("Fetching: " + url)

    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "MiceStTM-Installer/1.0"
        }
    )

    with urllib.request.urlopen(
        request,
        timeout=60
    ) as response:

        return response.read()


def download_file(
    url,
    destination,
    progress_callback=None
):

    os.makedirs(
        os.path.dirname(destination),
        exist_ok=True
    )

    if os.path.isfile(destination):

        size = os.path.getsize(destination)

        if size > 0:

            log(
                f"Already downloaded: {destination} "
                f"({format_size(size)})"
            )

            if progress_callback:
                progress_callback(size, size)

            return destination

        os.remove(destination)

    temporary = destination + ".download"

    log("Download started: " + url)

    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "MiceStTM-Installer/1.0"
        }
    )

    try:

        with urllib.request.urlopen(
            request,
            timeout=60
        ) as response:

            total = int(
                response.headers.get(
                    "Content-Length", 0
                )
            )

            downloaded = 0

            with open(temporary, "wb") as output:

                while True:

                    chunk = response.read(1024 * 256)

                    if not chunk:
                        break

                    output.write(chunk)

                    downloaded += len(chunk)

                    if progress_callback:

                        progress_callback(
                            downloaded,
                            total
                        )

            if downloaded == 0:

                raise RuntimeError(
                    "Downloaded file is empty."
                )

            os.replace(
                temporary,
                destination
            )

            log(
                f"Download completed: {destination} "
                f"({format_size(downloaded)})"
            )

            if progress_callback:
                progress_callback(
                    downloaded,
                    total or downloaded
                )

    except Exception:

        if os.path.exists(temporary):
            os.remove(temporary)

        raise

    return destination


# --------------------------------------------------
# Safe ZIP extraction
# --------------------------------------------------

def safe_extract(zip_path, destination):

    os.makedirs(destination, exist_ok=True)

    base = os.path.realpath(destination)

    log("Extracting: " + zip_path)

    with zipfile.ZipFile(zip_path) as archive:

        for member in archive.infolist():

            target = os.path.realpath(
                os.path.join(
                    destination,
                    member.filename
                )
            )

            if os.path.commonpath(
                [base, target]
            ) != base:

                raise RuntimeError(
                    "Unsafe path in model archive."
                )

        archive.extractall(destination)

    log("Extraction completed.")


# --------------------------------------------------
# Vosk model detection
# --------------------------------------------------

def find_vosk_model(directory):

    if not os.path.isdir(directory):

        raise RuntimeError(
            "Vosk model directory does not exist: "
            + directory
        )

    log(
        "Searching Vosk model in: "
        + directory
    )

    for root, dirs, files in os.walk(directory):

        if (
            "am" in dirs
            and "conf" in dirs
            and os.path.isfile(
                os.path.join(
                    root,
                    "conf",
                    "model.conf"
                )
            )
        ):

            model_path = os.path.realpath(root)

            log(
                "Vosk model found: "
                + model_path
            )

            return model_path

    raise RuntimeError(
        "Could not identify Vosk model.\n"
        "Expected structure:\n"
        "model/am/\n"
        "model/conf/model.conf\n"
        "Search directory: "
        + directory
    )


# --------------------------------------------------
# Vosk download
# --------------------------------------------------


def download_vosk_model(
    model_name,
    progress_callback=None
):

    os.makedirs(
        VOSK_CACHE,
        exist_ok=True
    )

    model_dir = os.path.join(
        VOSK_CACHE,
        model_name
    )

    zip_path = os.path.join(
        VOSK_CACHE,
        model_name + ".zip"
    )

    extract_dir = os.path.join(
        VOSK_CACHE,
        "extract_" + model_name
    )

    log(
        "Preparing Vosk model: "
        + model_name
    )

    # ------------------------------------------
    # Reuse existing valid model
    # ------------------------------------------

    if os.path.isdir(model_dir):

        try:

            model_path = find_vosk_model(
                model_dir
            )

            log(
                "Using existing Vosk model: "
                + model_path
            )

            if progress_callback:
                progress_callback(1, 1)

            return model_path

        except Exception as error:

            log(
                "Existing Vosk model invalid: "
                + str(error)
            )

            shutil.rmtree(
                model_dir,
                ignore_errors=True
            )

    # ------------------------------------------
    # Remove incomplete previous files
    # ------------------------------------------

    if os.path.isfile(zip_path):
        os.remove(zip_path)

    if os.path.exists(extract_dir):

        shutil.rmtree(
            extract_dir,
            ignore_errors=True
        )

    os.makedirs(
        extract_dir,
        exist_ok=True
    )

    url = (
        f"{VOSK_URL}/{model_name}.zip"
    )

    # ------------------------------------------
    # Download ZIP
    # ------------------------------------------

    download_file(
        url,
        zip_path,
        progress_callback
    )

    try:

        # --------------------------------------
        # Extract archive
        # --------------------------------------

        safe_extract(
            zip_path,
            extract_dir
        )

        # --------------------------------------
        # Locate actual Vosk model
        # --------------------------------------

        extracted = find_vosk_model(
            extract_dir
        )

        # --------------------------------------
        # Move model into cache directory
        # --------------------------------------

        shutil.move(
            extracted,
            model_dir
        )

        # --------------------------------------
        # Verify installed cache model
        # --------------------------------------

        result = find_vosk_model(
            model_dir
        )

        log(
            "Vosk model ready: "
            + result
        )

        return result

    finally:

        # --------------------------------------
        # Remove temporary extraction
        # --------------------------------------

        shutil.rmtree(
            extract_dir,
            ignore_errors=True
        )

        # --------------------------------------
        # Remove downloaded ZIP
        # --------------------------------------

        if os.path.isfile(zip_path):
            os.remove(zip_path)

# --------------------------------------------------
# Vosk catalog
# --------------------------------------------------

class VoskParser(HTMLParser):

    def __init__(self):

        super().__init__()

        self.models = {}
        self.current_model = None
        self.row_text = ""
        self.in_row = False
        self.config = load_config()
        self.settings_entries = {}
        self.settings_textviews = {}

    def handle_starttag(self, tag, attrs):

        if tag == "tr":

            self.in_row = True
            self.current_model = None
            self.row_text = ""

        if tag == "a":

            for key, value in attrs:

                if key == "href" and value:

                    filename = value.rsplit(
                        "/", 1
                    )[-1]

                    if filename.endswith(".zip"):

                        self.current_model = (
                            filename[:-4]
                        )

    def handle_data(self, data):

        if self.in_row:
            self.row_text += data + " "

    def handle_endtag(self, tag):

        if tag == "tr" and self.in_row:

            if self.current_model:

                match = re.search(
                    r'\b(\d+(?:\.\d+)?)\s*([MG])\b',
                    self.row_text,
                    re.IGNORECASE
                )

                size = (
                    match.group(0)
                    if match
                    else "Unknown"
                )

                self.models[
                    self.current_model
                ] = size

            self.in_row = False


def load_vosk_models():

    html = fetch_url(
        VOSK_URL
    ).decode(
        "utf-8",
        errors="replace"
    )

    parser = VoskParser()
    parser.feed(html)

    return dict(
        sorted(parser.models.items())
    )


# --------------------------------------------------
# Piper catalog
# --------------------------------------------------

def load_piper_voices():

    data = json.loads(
        fetch_url(PIPER_JSON_URL)
    )

    languages = {}

    for key, voice in data.items():

        files = voice.get("files", {})

        for onnx in files:

            if not onnx.endswith(".onnx"):
                continue

            json_file = onnx + ".json"

            if json_file not in files:
                continue

            language = voice.get(
                "language", {}
            )

            language_name = language.get(
                "name_english",
                "Unknown"
            )

            code = language.get(
                "code", ""
            )

            quality = voice.get(
                "quality", "unknown"
            ).upper()

            info = {

                "key": key,

                "name": voice.get(
                    "name", key
                ),

                "code": code,

                "native": language.get(
                    "name_native", ""
                ),

                "quality": quality,

                "onnx": onnx,

                "json": json_file,

                "size": files[onnx].get(
                    "size_bytes", 0
                ),

                "json_size": files[
                    json_file
                ].get("size_bytes", 0),

                "url": PIPER_BASE_URL + onnx,

                "json_url": (
                    PIPER_BASE_URL + json_file
                )
            }

            languages.setdefault(
                language_name, []
            ).append(info)

    for name in languages:

        languages[name].sort(
            key=lambda v: (
                v["name"].lower(),
                v["quality"]
            )
        )

    return dict(
        sorted(languages.items())
    )


# --------------------------------------------------
# Language helpers
# --------------------------------------------------

def get_system_language():

    try:

        lang = locale.getlocale()[0]

        if lang:
            return lang.split("_")[0].lower()

    except Exception:
        pass

    return "en"


def get_tesseract_language(code):

    mapping = {

        "de": "deu",
        "en": "eng",
        "fr": "fra",
        "es": "spa",
        "it": "ita",
        "nl": "nld",
        "pt": "por",
        "pl": "pol",
        "ru": "rus",
        "uk": "ukr",
        "cs": "ces",
        "sv": "swe",
        "da": "dan",
        "fi": "fin",
        "tr": "tur",
        "el": "ell"
    }

    return mapping.get(
        code[:2].lower(),
        code[:2].lower()
    )


def format_size(size):

    size = int(size)

    if size >= 1024 ** 3:

        return (
            f"{size / (1024 ** 3):.2f} GB"
        )

    if size >= 1024 ** 2:

        return (
            f"{size / (1024 ** 2):.1f} MB"
        )

    if size >= 1024:

        return (
            f"{size / 1024:.1f} KB"
        )

    return f"{size} Bytes"


# --------------------------------------------------
# Terminal helper
# --------------------------------------------------

def launch_in_terminal(command):

    terminals = [

        (
            "mate-terminal",
            [
                "mate-terminal",
                "--title=MiceStTM Speech Recognition",
                "--",
                *command
            ]
        ),

        (
            "gnome-terminal",
            [
                "gnome-terminal",
                "--title=MiceStTM Speech Recognition",
                "--",
                *command
            ]
        ),

        (
            "xfce4-terminal",
            [
                "xfce4-terminal",
                "--title=MiceStTM Speech Recognition",
                "--execute",
                *command
            ]
        ),

        (
            "konsole",
            [
                "konsole",
                "--title",
                "MiceStTM Speech Recognition",
                "-e",
                *command
            ]
        ),

        (
            "xterm",
            [
                "xterm",
                "-title",
                "MiceStTM Speech Recognition",
                "-e",
                *command
            ]
        )
    ]

    for executable, terminal_command in terminals:

        if shutil.which(executable):

            log(
                "Starting terminal: " + executable
            )

            subprocess.Popen(
                terminal_command
            )

            return

    raise RuntimeError(
        "No supported terminal emulator found."
    )


# --------------------------------------------------
# Main GTK application
# --------------------------------------------------

class MiceStTMInstaller:



    def __init__(self):
        self.config = load_config()
        self.initialize_config_defaults()
        self.settings_entries = {}
        self.settings_textviews = {}
        self.window = Gtk.Window(
            title=WINDOW_TITLE
        )

        self.window.set_default_size(
            900, 760
        )

        self.window.set_position(
            Gtk.WindowPosition.CENTER
        )

        self.window.connect(
            "destroy",
            self.on_destroy
        )

        self.vosk_models = {}
        self.piper_languages = {}

        self.selected_voice = None
        self.selected_vosk = None

        self.piper_process = None
        self.piper_playback = None

        self.piper_busy = False
        self.vosk_test_busy = False
        self.installing = False

        self.piper_stop = threading.Event()

        self.build_interface()

        self.window.show_all()

        self.load_catalogs()




    def on_preview_setting(
        self, button, textview, section, key
    ):

        if not self.selected_voice:
            self.show_error(
                "Please select a Piper voice first."
            )
            return

        if self.piper_busy or self.installing:
            return

        buffer = textview.get_buffer()

        start, end = buffer.get_bounds()

        text = buffer.get_text(
            start, end, True
        ).strip()

        if not text:
            self.show_error(
                "No text available for preview."
            )
            return

        if not shutil.which("piper"):
            self.show_error(
                "Piper executable not found."
            )
            return

        if not shutil.which("mpv"):
            self.show_error(
                "MPV player not found."
            )
            return

        self.piper_busy = True
        self.piper_stop.clear()

        button.set_sensitive(False)

        self.voice_stop_button.set_sensitive(True)

        voice = self.selected_voice.copy()

        progress = self.settings_preview_progress[
            (section, key)
        ]

        status = self.settings_preview_status[
            (section, key)
        ]

        progress.set_fraction(0)
        progress.set_text("Preparing...")

        status.set_text(
            "Checking Piper model..."
        )

        self.voice_progress.set_fraction(0)
        self.voice_status.set_text(
            "Settings preview running..."
        )

        self.update_install_button()

        threading.Thread(
            target=self.settings_preview_worker,
            args=(
                voice,
                text,
                button,
                section,
                key
            ),
            daemon=True
        ).start()


    def settings_preview_worker(
        self,
        voice,
        text,
        button,
        section,
        key
    ):

        target = (
            self.settings_preview_progress[(section, key)],
            self.settings_preview_status[(section, key)]
        )

        try:

            self.piper_worker(
                voice,
                text,
                progress_target=target
            )

        finally:

            GLib.idle_add(
                self.settings_preview_finished,
                button,
                section,
                key
            )


    def settings_preview_finished(
        self,
        button,
        section,
        key
    ):

        self.piper_busy = False

        button.set_sensitive(
            not self.installing
        )

        self.voice_stop_button.set_sensitive(False)

        self.update_install_button()

        return False



    def initialize_config_defaults(self):

        defaults = {
            "scanner": {
                "say_scan_letter": (
                    "The letter is being scanned. This will take a moment! "
                    "The document is saved under the filenames: "
                    "letter_original.png, letter_rotated.png, "
                    "and letter_inverted_and_rotated.png."
                ),
                "say_error_no_scanner_found": (
                    "Error! No scanner found."
                ),
                "say_path_not_found": (
                    "Warning! Error! Edit directory not found."
                ),
                "say_please_wait": (
                    "Please wait!"
                )
            }
        }

        for section, values in defaults.items():

            if not self.config.has_section(section):
                self.config.add_section(section)

            for key, value in values.items():

                if not self.config.has_option(section, key):
                    self.config.set(section, key, value)


    # --------------------------------------------------
    # Configuration file editor
    # --------------------------------------------------

    def add_settings_editor(
        self,
        parent,
        label,
        section,
        key
    ):

        row = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL,
            spacing=8
        )

        label_widget = Gtk.Label(label=label)
        label_widget.set_xalign(0)

        entry = Gtk.Entry()

        entry.set_text(
            get_config_value(
                self.config,
                section,
                key
            )
        )

        self.settings_entries[(section, key)] = entry

        button = Gtk.Button(label="Open Editor")

        button.connect(
            "clicked",
            self.on_open_config_editor,
            entry
        )

        row.pack_start(label_widget, True, True, 0)
        row.pack_start(button, False, False, 0)

        parent.pack_start(row, False, False, 3)





    def on_open_config_editor(self, button, entry):

        # Standardmäßig den Inhalt des Entry verwenden
        filename = expand_config_path(
            entry.get_text().strip()
        )

        replacement_files = (
            "speech_replace_file",
            "number_replace_file"
        )

        # Prüfen, ob es sich um eine Replacement-Datei handelt
        for key in replacement_files:

            if entry is self.settings_entries.get(
                ("micesttm", key)
            ):

                # Verzeichnis aus macro_path lesen
                macro_entry = self.settings_entries.get(
                    ("micesttm", "macro_path")
                )

                if not macro_entry:
                    self.show_error(
                        "Macro directory not configured."
                    )
                    return

                macro_dir = expand_config_path(
                    macro_entry.get_text().strip()
                )

                # Tatsächlichen Dateinamen aus der INI lesen
                replacement_filename = entry.get_text().strip()

                if not replacement_filename:
                    self.show_error(
                        "Replacement filename is empty."
                    )
                    return

                # Absoluten Dateinamen nicht erneut mit macro_path verbinden
                if os.path.isabs(replacement_filename):

                    filename = replacement_filename

                else:

                    filename = os.path.join(
                        macro_dir,
                        replacement_filename
                    )

                break

        # Datei überprüfen
        if not os.path.isfile(filename):

            self.show_error(
                "File not found:\n" + filename
            )
            return

        # Verfügbaren Editor suchen
        editors = [
            "mousepad",
            "xed",
            "gedit",
            "kate",
            "pluma",
            "leafpad"
        ]

        for editor in editors:

            executable = shutil.which(editor)

            if executable:

                try:

                    subprocess.Popen([
                        executable,
                        filename
                    ])

                    return

                except Exception as error:

                    log(str(error))

        self.show_error(
            "No supported text editor found."
        )



    # --------------------------------------------------
    # Settings file chooser
    # --------------------------------------------------

    def on_settings_file_select(
        self,
        button,
        entry,
        directory,
        home_only,
        executable
    ):

        if directory:

            action = Gtk.FileChooserAction.SELECT_FOLDER
            title = "Select directory"

        else:

            action = Gtk.FileChooserAction.OPEN
            title = "Select file"

        dialog = Gtk.FileChooserDialog(
            title=title,
            parent=self.window,
            action=action
        )

        dialog.add_buttons(
            "Abort",
            Gtk.ResponseType.CANCEL,
            "Select",
            Gtk.ResponseType.ACCEPT
        )

        current = expand_config_path(
            entry.get_text()
        )

        if os.path.exists(current):

            if directory and os.path.isdir(current):
                dialog.set_filename(current)

            elif not directory and os.path.isfile(current):
                dialog.set_filename(current)

        if home_only:

            home = os.path.realpath(
                os.path.expanduser("~")
            )

            dialog.set_current_folder(home)

        response = dialog.run()

        if response == Gtk.ResponseType.ACCEPT:

            filename = dialog.get_filename()

            if home_only:

                home = os.path.realpath(
                    os.path.expanduser("~")
                )

                selected = os.path.realpath(filename)

                try:

                    if os.path.commonpath(
                        [home, selected]
                    ) != home:

                        self.show_error(
                            "Only directories within the home directory "
                            "are allowed."
                        )

                        dialog.destroy()
                        return

                except ValueError:

                    self.show_error(
                        "Invalid directory."
                    )

                    dialog.destroy()
                    return

            if executable:
                entry.set_text(filename)
            else:
                entry.set_text(make_config_path(filename))

        dialog.destroy()






    # --------------------------------------------------
    # Test configuration commands
    # --------------------------------------------------

    def on_test_config_command(self, button, entry):

        command = entry.get_text().strip()

        if not command:
            return

        try:

            import shlex

            arguments = shlex.split(command)

            if not arguments:
                return

            executable = shutil.which(arguments[0])

            if not executable:
                raise RuntimeError(
                    "Program not found: " + arguments[0]
                )

            arguments[0] = executable

            subprocess.Popen(
                arguments,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )

            self.settings_status.set_text(
                "Command was executedt."
            )

        except Exception as error:

            self.show_error(str(error))




    # --------------------------------------------------
    # Translation
    # --------------------------------------------------

    def on_translate_setting(
        self,
        button,
        textview,
        section,
        key
    ):

        buffer = textview.get_buffer()

        start, end = buffer.get_bounds()

        original = buffer.get_text(
            start,
            end,
            True
        ).strip()

        if not original:
            return

        # Use currently selected Piper language
        target = get_system_language()

        if self.selected_voice:
            target = self.selected_voice["code"][:2].lower()

        self.settings_status.set_text(
            "Translation in progress..."
        )

        button.set_sensitive(False)

        threading.Thread(
            target=self.translation_worker,
            args=(textview, button, original, target),
            daemon=True
        ).start()




    def translation_worker(
        self,
        textview,
        button,
        original,
        target
    ):

        try:

            import urllib.parse

            url = (
                "https://translate.googleapis.com/"
                "translate_a/single?"
                + urllib.parse.urlencode({
                    "client": "gtx",
                    "sl": "auto",
                    "tl": target,
                    "dt": "t",
                    "q": original
                })
            )

            request = urllib.request.Request(
                url,
                headers={
                    "User-Agent": "Mozilla/5.0"
                }
            )

            with urllib.request.urlopen(
                request,
                timeout=30
            ) as response:

                result = json.loads(
                    response.read().decode("utf-8")
                )

            translated = "".join(
                part[0]
                for part in result[0]
                if part[0]
            )

            GLib.idle_add(
                self.translation_finished,
                textview,
                button,
                translated,
                None
            )

        except Exception as error:

            GLib.idle_add(
                self.translation_finished,
                textview,
                button,
                None,
                str(error)
            )



    def translation_finished(
        self,
        textview,
        button,
        translated,
        error
    ):

        button.set_sensitive(True)

        if error:

            self.settings_status.set_text(
                "Translation failed: " + error
            )

            log("Translation error: " + error)

            return False

        buffer = textview.get_buffer()

        buffer.set_text(translated)

        self.settings_status.set_text(
            "Translation completed. Click Save Settings to save."
        )

        return False






    # --------------------------------------------------
    # Save settings
    # --------------------------------------------------

    def on_save_settings(self, button):

        try:

            # Ordinary entries

            for (section, key), entry in self.settings_entries.items():

                set_config_value(
                    self.config,
                    section,
                    key,
                    entry.get_text().strip()
                )

            # Multiline text fields

            for (section, key), textview in self.settings_textviews.items():

                buffer = textview.get_buffer()

                start, end = buffer.get_bounds()

                value = buffer.get_text(
                    start,
                    end,
                    True
                )

                set_config_value(
                    self.config,
                    section,
                    key,
                    value
                )

            # Save INI

            save_config(self.config)

            self.settings_status.set_text(
                "Settings saved successfully."
            )

            self.status.set_text(
                "Configuration saved: " + CONFIG_PATH
            )

            log("Configuration saved.")

        except Exception as error:

            self.show_error(
                "Error saving:\n" + str(error)
            )



    def add_settings_entry(
        self,
        parent,
        label,
        section,
        key,
        test=False
    ):

        row = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL,
            spacing=8
        )

        label_widget = Gtk.Label(label=label)
        label_widget.set_xalign(0)
        label_widget.set_size_request(210, -1)

        entry = Gtk.Entry()

        entry.set_text(
            get_config_value(
                self.config,
                section,
                key
            )
        )

        self.settings_entries[
            (section, key)
        ] = entry

        row.pack_start(
            label_widget,
            False,
            False,
            0
        )

        row.pack_start(
            entry,
            True,
            True,
            0
        )

        if test:

            button = Gtk.Button(label="Test")

            button.connect(
                "clicked",
                self.on_test_config_command,
                entry
            )

            row.pack_start(
                button,
                False,
                False,
                0
            )

        parent.pack_start(
            row,
            False,
            False,
            3
        )


    def add_settings_file(
        self,
        parent,
        label,
        section,
        key,
        directory=False,
        home_only=False,
        executable=False
    ):

        self.add_settings_entry(
            parent,
            label,
            section,
            key
        )

        entry = self.settings_entries[
            (section, key)
        ]

        row = entry.get_parent()

        button = Gtk.Button(
            label="Choose..."
        )

        button.connect(
            "clicked",
            self.on_settings_file_select,
            entry,
            directory,
            home_only,
            executable
        )

        row.pack_start(
            button,
            False,
            False,
            0
        )



    def add_settings_text(
        self,
        parent,
        label,
        section,
        key
    ):

        frame = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=6
        )

        heading = Gtk.Label(label=label)
        heading.set_xalign(0)

        # ------------------------------------------
        # Textfeld mit sichtbarem Rahmen
        # ------------------------------------------

        textview = Gtk.TextView()

        textview.set_wrap_mode(
            Gtk.WrapMode.WORD_CHAR
        )

        textview.set_left_margin(6)
        textview.set_right_margin(6)
        textview.set_top_margin(6)
        textview.set_bottom_margin(6)

        textview.set_name("settings-textview")

        buffer = textview.get_buffer()

        buffer.set_text(
            get_config_value(
                self.config,
                section,
                key
            )
        )

        self.settings_textviews[
            (section, key)
        ] = textview

        frame_border = Gtk.Frame()

        frame_border.set_shadow_type(
            Gtk.ShadowType.IN
        )

        frame_border.add(textview)

        scroll = Gtk.ScrolledWindow()

        scroll.set_min_content_height(85)

        scroll.set_policy(
            Gtk.PolicyType.AUTOMATIC,
            Gtk.PolicyType.AUTOMATIC
        )

        scroll.add(frame_border)

        # ------------------------------------------
        # Buttons
        # ------------------------------------------

        buttons = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL,
            spacing=8
        )

        translate = Gtk.Button(
            label="Translate"
        )

        translate.connect(
            "clicked",
            self.on_translate_setting,
            textview,
            section,
            key
        )

        preview = Gtk.Button(
            label="Preview"
        )

        preview.connect(
            "clicked",
            self.on_preview_setting,
            textview,
            section,
            key
        )

        buttons.pack_start(
            translate,
            False,
            False,
            0
        )

        buttons.pack_start(
            preview,
            False,
            False,
            0
        )

        # ------------------------------------------
        # Eigene Fortschrittsanzeige
        # für dieses Textfeld
        # ------------------------------------------

        progress = Gtk.ProgressBar()

        progress.set_show_text(True)

        progress.set_fraction(0)

        progress.set_text("Ready")

        status = Gtk.Label(
            label="Ready"
        )

        status.set_xalign(0)

        if not hasattr(
            self,
            "settings_preview_progress"
        ):

            self.settings_preview_progress = {}

        if not hasattr(
            self,
            "settings_preview_status"
        ):

            self.settings_preview_status = {}

        self.settings_preview_progress[
            (section, key)
        ] = progress

        self.settings_preview_status[
            (section, key)
        ] = status

        # ------------------------------------------
        # Layout
        # ------------------------------------------

        frame.pack_start(
            heading,
            False,
            False,
            0
        )

        frame.pack_start(
            scroll,
            True,
            True,
            0
        )

        frame.pack_start(
            buttons,
            False,
            False,
            0
        )

        frame.pack_start(
            progress,
            False,
            False,
            0
        )

        frame.pack_start(
            status,
            False,
            False,
            0
        )

        parent.pack_start(
            frame,
            False,
            False,
            8
        )


    # --------------------------------------------------
    # Main interface
    # --------------------------------------------------

    def build_interface(self):

        main = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=10
        )

        main.set_border_width(15)

        self.window.add(main)

        title = Gtk.Label()

        title.set_markup(
            "<span size='xx-large' weight='bold'>"
            "MiceStTM Installer"
            "</span>"
        )

        main.pack_start(
            title, False, False, 5
        )

        subtitle = Gtk.Label(
            label=(
                "Speech Recognition and "
                "Text-to-Speech Configuration"
            )
        )

        main.pack_start(
            subtitle, False, False, 5
        )

        self.notebook = Gtk.Notebook()

        main.pack_start(
            self.notebook, True, True, 5
        )

        self.build_vosk_page()
        self.build_piper_page()
        self.build_install_page()
        self.build_settings_page()

        self.status = Gtk.Label(
            label="Loading catalogs..."
        )

        self.status.set_xalign(0)

        main.pack_start(
            self.status, False, False, 5
        )

    # --------------------------------------------------
    # Vosk page
    # --------------------------------------------------

    def build_vosk_page(self):

        page = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=10
        )

        page.set_border_width(15)

        page.pack_start(
            Gtk.Label(
                label="Vosk Speech Recognition"
            ),
            False, False, 5
        )

        page.pack_start(
            Gtk.Label(
                label="Select Model:"
            ),
            False, False, 0
        )

        self.vosk_combo = Gtk.ComboBoxText()

        self.vosk_combo.connect(
            "changed",
            self.on_vosk_changed
        )

        page.pack_start(
            self.vosk_combo,
            False, False, 5
        )

        self.vosk_info = Gtk.Label(
            label="Waiting for model catalog..."
        )

        self.vosk_info.set_xalign(0)

        page.pack_start(
            self.vosk_info,
            False, False, 5
        )

        page.pack_start(
            Gtk.Separator(
                orientation=Gtk.Orientation.HORIZONTAL
            ),
            False, False, 5
        )

        page.pack_start(
            Gtk.Label(
                label="Microphone Configuration"
            ),
            False, False, 5
        )

        self.sound_settings_button = Gtk.Button(
            label="Open Sound Settings"
        )

        self.sound_settings_button.connect(
            "clicked",
            self.on_sound_settings_clicked
        )

        page.pack_start(
            self.sound_settings_button,
            False, False, 5
        )

        self.vosk_test_button = Gtk.Button(
            label="Start / Stop Recognition Test"
        )

        self.vosk_test_button.connect(
            "clicked",
            self.on_vosk_test_clicked
        )

        self.vosk_test_button.set_sensitive(False)

        page.pack_start(
            self.vosk_test_button,
            False, False, 5
        )

        self.vosk_test_info = Gtk.Label(
            label=(
                "The actual MiceStTM recognition "
                "application is used for testing.\n"
                "Click again to stop the running test."
            )
        )

        self.vosk_test_info.set_xalign(0)

        page.pack_start(
            self.vosk_test_info,
            False, False, 5
        )

        self.vosk_test_progress = Gtk.ProgressBar()

        self.vosk_test_progress.set_show_text(True)

        page.pack_start(
            self.vosk_test_progress,
            False, False, 5
        )

        self.notebook.append_page(
            page,
            Gtk.Label(label="Vosk")
        )

    # --------------------------------------------------
    # Piper page
    # --------------------------------------------------

    def build_piper_page(self):

        page = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=12
        )

        page.set_border_width(15)

        page.pack_start(
            Gtk.Label(
                label="Piper Text-to-Speech"
            ),
            False, False, 5
        )

        page.pack_start(
            Gtk.Label(
                label="Select Language:"
            ),
            False, False, 0
        )

        self.piper_language_combo = Gtk.ComboBoxText()

        self.piper_language_combo.connect(
            "changed",
            self.on_piper_language_changed
        )

        page.pack_start(
            self.piper_language_combo,
            False, False, 5
        )

        page.pack_start(
            Gtk.Label(
                label="Available Voices:"
            ),
            False, False, 0
        )

        self.piper_voice_combo = Gtk.ComboBoxText()

        self.piper_voice_combo.connect(
            "changed",
            self.on_piper_voice_changed
        )

        page.pack_start(
            self.piper_voice_combo,
            False, False, 5
        )

        self.piper_info = Gtk.Label(
            label="Waiting for voice catalog..."
        )

        self.piper_info.set_xalign(0)

        page.pack_start(
            self.piper_info,
            False, False, 5
        )

        page.pack_start(
            Gtk.Label(
                label="Test Text:"
            ),
            False, False, 0
        )

        self.test_text = Gtk.Entry()

        self.test_text.set_text(
            "Hello! This is a voice test from MiceStTM."
        )

        page.pack_start(
            self.test_text,
            False, False, 5
        )

        self.voice_test_button = Gtk.Button(
            label="Test Voice"
        )

        self.voice_test_button.connect(
            "clicked",
            self.on_test_voice
        )

        self.voice_test_button.set_sensitive(False)

        page.pack_start(
            self.voice_test_button,
            False, False, 5
        )

        self.voice_stop_button = Gtk.Button(
            label="Stop Voice"
        )

        self.voice_stop_button.connect(
            "clicked",
            self.on_stop_voice
        )

        self.voice_stop_button.set_sensitive(False)

        page.pack_start(
            self.voice_stop_button,
            False, False, 5
        )

        self.voice_status = Gtk.Label(
            label="Ready"
        )

        self.voice_status.set_xalign(0)

        page.pack_start(
            self.voice_status,
            False, False, 5
        )

        self.voice_progress = Gtk.ProgressBar()

        self.voice_progress.set_show_text(True)

        page.pack_start(
            self.voice_progress,
            False, False, 5
        )

        self.notebook.append_page(
            page,
            Gtk.Label(label="Piper")
        )

    # --------------------------------------------------
    # Installation page
    # --------------------------------------------------

    def build_install_page(self):

        page = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=15
        )

        page.set_border_width(15)

        page.pack_start(
            Gtk.Label(
                label="Installation"
            ),
            False, False, 5
        )

        self.install_info = Gtk.Label(
            label=(
                "Select your models before installation."
            )
        )

        self.install_info.set_xalign(0)

        page.pack_start(
            self.install_info,
            False, False, 5
        )

        self.progress = Gtk.ProgressBar()

        self.progress.set_show_text(True)

        page.pack_start(
            self.progress,
            False, False, 5
        )

        self.install_button = Gtk.Button(
            label="Install Selected Models"
        )

        self.install_button.connect(
            "clicked",
            self.on_install
        )

        self.install_button.set_sensitive(False)

        page.pack_start(
            self.install_button,
            False, False, 5
        )

        self.notebook.append_page(
            page,
            Gtk.Label(label="Installation")
        )




    # --------------------------------------------------
    # Settings page
    # --------------------------------------------------


    def build_settings_page(self):

        page = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=10
        )

        page.set_border_width(15)

        scroll = Gtk.ScrolledWindow()

        scroll.set_policy(
            Gtk.PolicyType.AUTOMATIC,
            Gtk.PolicyType.AUTOMATIC
        )

        content = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=10
        )

        scroll.add(content)

        # ------------------------------------------
        # Speech recognition
        # ------------------------------------------

        self.add_settings_entry(
            content,
            "Selected Language",
            "language",
            "scanner_language"
        )

        self.add_settings_entry(
            content,
            "Wakeword",
            "micesttm",
            "wakeword"
        )

        self.add_settings_entry(
            content,
            "Speech Model Path",
            "micesttm",
            "speech_model_path"
        )

        self.add_settings_file(
            content,
            "Macro Directory",
            "micesttm",
            "macro_path",
            directory=True
        )

        self.add_settings_file(
            content,
            "Upper Word List",
            "micesttm",
            "upper_word_list_file"
        )

        self.add_settings_editor(
            content,
            "Edit Number Replacement",
            "micesttm",
            "number_replace_file"
        )

        self.add_settings_editor(
            content,
            "Edit Speech Replacement",
            "micesttm",
            "speech_replace_file"
        )

        self.add_settings_entry(
            content,
            "MPV Player Command",
            "micesttm",
            "tts_player"
        )

        self.add_settings_entry(
            content,
            "Mute Command",
            "micesttm",
            "mutespeaker",
            test=True
        )

        self.add_settings_entry(
            content,
            "Unmute Command",
            "micesttm",
            "unmutespeaker",
            test=True
        )

        self.add_settings_file(
            content,
            "Signal Audio File",
            "micesttm",
            "signal"
        )

        # ------------------------------------------
        # Piper
        # ------------------------------------------

        self.add_settings_entry(
            content,
            "Piper Model Path",
            "say",
            "pipermodeldir"
        )

        # ------------------------------------------
        # Scanner
        # ------------------------------------------

        self.add_settings_file(
            content,
            "Scanner Output Directory",
            "scanner",
            "outputdir",
            directory=True,
            home_only=True
        )

        self.add_settings_entry(
            content,
            "Scanner Output Text",
            "scanner",
            "outputtext"
        )

        self.add_settings_text(
            content,
            "Scan Letter Message",
            "scanner",
            "say_scan_letter"
        )

        self.add_settings_text(
            content,
            "Scanner Error Message",
            "scanner",
            "say_error_no_scanner_found"
        )

        self.add_settings_text(
            content,
            "Directory Error Message",
            "scanner",
            "say_path_not_found"
        )

        self.add_settings_text(
            content,
            "Please Wait Message",
            "scanner",
            "say_please_wait"
        )

        # ------------------------------------------
        # Language
        # ------------------------------------------

        self.add_settings_entry(
            content,
            "Tesseract Language",
            "language",
            "tesseract_language"
        )

        # ------------------------------------------
        # File watcher
        # ------------------------------------------

        self.add_settings_file(
            content,
            "Read Aloud Directory",
            "file_read__watcher",
            "path_to_watch",
            directory=True
        )

        # ------------------------------------------
        # Internal TTS Player
        # ------------------------------------------

        self.add_settings_entry(
            content,
            "Internal Player Speed",
            "tts",
            "speed"
        )

        self.add_settings_entry(
            content,
            "Internal Player Pitch",
            "tts",
            "pitch"
        )

        # ------------------------------------------
        # Save button
        # ------------------------------------------

        page.pack_start(
            scroll,
            True,
            True,
            0
        )

        save_button = Gtk.Button(
            label="Save Settings"
        )

        save_button.connect(
            "clicked",
            self.on_save_settings
        )

        page.pack_start(
            save_button,
            False,
            False,
            5
        )

        self.settings_status = Gtk.Label(
            label="Settings not saved."
        )

        page.pack_start(
            self.settings_status,
            False,
            False,
            0
        )

        self.notebook.append_page(
            page,
            Gtk.Label(label="Settings")
        )


    # --------------------------------------------------
    # Catalog loading
    # --------------------------------------------------

    def load_catalogs(self):

        threading.Thread(
            target=self.catalog_worker,
            daemon=True
        ).start()

    def catalog_worker(self):

        try:

            log("Loading Vosk catalog.")

            vosk_models = load_vosk_models()

            log("Loading Piper catalog.")

            piper_voices = load_piper_voices()

            GLib.idle_add(
                self.catalogs_loaded,
                vosk_models,
                piper_voices
            )

        except Exception as error:

            log("Catalog error: " + str(error))

            GLib.idle_add(
                self.show_error,
                str(error)
            )

    def catalogs_loaded(self, vosk, piper):

        self.vosk_models = vosk
        self.piper_languages = piper

        self.vosk_combo.remove_all()

        for model, size in vosk.items():

            self.vosk_combo.append_text(
                f"{model} ({size})"
            )

        self.piper_language_combo.remove_all()

        for language in piper:

            self.piper_language_combo.append_text(
                language
            )

        system_language = get_system_language()

        selected_index = -1

        for index, language in enumerate(piper):

            if any(
                voice["code"].lower().startswith(
                    system_language
                )
                for voice in piper[language]
            ):

                selected_index = index
                break

        if selected_index < 0 and piper:
            selected_index = 0





        # ------------------------------------------
        # Restore saved Piper voice
        # ------------------------------------------

        saved_piper_path = get_config_value(
            self.config,
            "say",
            "pipermodeldir"
        )

        saved_piper_name = os.path.basename(
            expand_config_path(saved_piper_path)
        )

        if selected_index >= 0:

            # Search saved voice
            for index, language in enumerate(piper):

                for voice_index, voice in enumerate(
                    piper[language]
                ):

                    if os.path.basename(
                        voice["onnx"]
                    ) == saved_piper_name:

                        selected_index = index

                        break

                else:
                    continue

                break

            self.piper_language_combo.set_active(
                selected_index
            )

            # Restore voice selection
            for voice_index, voice in enumerate(
                self.piper_languages[
                    list(self.piper_languages.keys())[selected_index]
                ]
            ):

                if os.path.basename(
                    voice["onnx"]
                ) == saved_piper_name:

                    self.piper_voice_combo.set_active(
                        voice_index
                    )

                    break






        # ------------------------------------------
        # Restore saved Vosk model
        # ------------------------------------------

        saved_vosk_path = get_config_value(
            self.config,
            "micesttm",
            "speech_model_path"
        )

        saved_vosk_name = os.path.basename(
            expand_config_path(saved_vosk_path)
        )

        vosk_index = 0

        for index, model in enumerate(vosk.keys()):

            if model == saved_vosk_name:
                vosk_index = index
                break

        if vosk:
            self.vosk_combo.set_active(vosk_index)


        self.status.set_text(
            f"{len(vosk)} Vosk models and "
            f"{sum(len(v) for v in piper.values())} "
            "Piper voices loaded."
        )

        self.update_install_button()

        return False

    # --------------------------------------------------
    # Error dialog
    # --------------------------------------------------

    def show_error(self, message):

        self.status.set_text(
            "Error: " + message
        )

        dialog = Gtk.MessageDialog(
            transient_for=self.window,
            flags=0,
            message_type=Gtk.MessageType.ERROR,
            buttons=Gtk.ButtonsType.CLOSE,
            text="Operation failed"
        )

        dialog.format_secondary_text(
            message
        )

        dialog.run()
        dialog.destroy()

        return False

    # --------------------------------------------------
    # Selection handling
    # --------------------------------------------------

    def update_install_button(self):

        ready = bool(
            self.selected_vosk
            and self.selected_voice
        )

        self.install_button.set_sensitive(
            ready and not self.installing
        )

        self.vosk_test_button.set_sensitive(
            bool(self.selected_vosk)
            and not self.vosk_test_busy
            and not self.installing
        )

        self.voice_test_button.set_sensitive(
            bool(self.selected_voice)
            and not self.piper_busy
            and not self.installing
        )

    def on_vosk_changed(self, combo):

        index = combo.get_active()

        if index < 0:
            return

        self.selected_vosk = list(
            self.vosk_models.keys()
        )[index]


        entry = self.settings_entries.get(
            ("micesttm", "speech_model_path")
        )

        if entry:
            entry.set_text(
                os.path.join(
                    MODEL_DIR,
                    self.selected_vosk
                )
            )

        self.vosk_info.set_text(
            f"Selected model: {self.selected_vosk}\n"
            f"Download size: "
            f"{self.vosk_models[self.selected_vosk]}"
        )

        self.vosk_test_info.set_text(
            "Selected model: " + self.selected_vosk
        )

        self.vosk_test_progress.set_fraction(0)

        self.status.set_text(
            "Selected Vosk model: "
            + self.selected_vosk
        )


        self.update_install_button()

    def on_piper_language_changed(self, combo):

        index = combo.get_active()

        if index < 0:
            return

        language = list(
            self.piper_languages.keys()
        )[index]

        self.selected_voice = None

        self.piper_voice_combo.remove_all()

        for voice in self.piper_languages[language]:

            self.piper_voice_combo.append_text(
                f"{voice['key']} ({voice['quality']})"
            )

        if self.piper_languages[language]:

            self.piper_voice_combo.set_active(0)

        self.update_install_button()

    def on_piper_voice_changed(self, combo):

        li = self.piper_language_combo.get_active()
        vi = combo.get_active()

        if li < 0 or vi < 0:
            return

        language = list(
            self.piper_languages.keys()
        )[li]

        self.selected_voice = (
            self.piper_languages[language][vi]
        )

        entry = self.settings_entries.get(
            ("say", "pipermodeldir")
        )

        if entry:
            entry.set_text(
                os.path.join(
                    VOICE_DIR,
                    os.path.basename(
                        self.selected_voice["onnx"]
                    )
                )
            )

        language_code = self.selected_voice["code"][:2].lower()

        scanner_entry = self.settings_entries.get(
            ("language", "scanner_language")
        )

        tesseract_entry = self.settings_entries.get(
            ("language", "tesseract_language")
        )

        if scanner_entry:
            scanner_entry.set_text(language_code)

        if tesseract_entry:
            tesseract_entry.set_text(
                get_tesseract_language(language_code)
            )

        voice = self.selected_voice

        self.piper_info.set_text(
            f"Voice: {voice['key']}\n"
            f"Language: {language} ({voice['code']})\n"
            f"Quality: {voice['quality']}\n"
            f"ONNX size: {format_size(voice['size'])}\n"
            f"JSON size: {format_size(voice['json_size'])}"
        )

        self.update_install_button()

    # --------------------------------------------------
    # Sound settings
    # --------------------------------------------------

    def on_sound_settings_clicked(self, button):

        commands = [

            ["mate-volume-control"],

            ["pavucontrol"],

            ["gnome-control-center", "sound"]

        ]

        for command in commands:

            if shutil.which(command[0]):

                try:

                    subprocess.Popen(command)

                    self.status.set_text(
                        "Sound settings opened."
                    )

                    return

                except Exception as error:

                    log(str(error))

        self.show_error(
            "No compatible sound settings application found."
        )

    # --------------------------------------------------
    # Download progress helpers
    # --------------------------------------------------

    def download_progress(
        self,
        downloaded,
        total,
        filename,
        target
    ):

        progress, status = target

        if total > 0:

            fraction = min(
                downloaded / total,
                1.0
            )

            progress.set_fraction(fraction)

            progress.set_text(
                f"{fraction * 100:.1f}%"
            )

            status.set_text(
                f"{filename}: "
                f"{format_size(downloaded)} / "
                f"{format_size(total)}"
            )

        else:

            progress.pulse()

            progress.set_text(
                format_size(downloaded)
            )

            status.set_text(
                f"{filename}: "
                f"{format_size(downloaded)} downloaded"
            )

        return False

    def make_progress_callback(
        self,
        filename,
        target
    ):

        def callback(downloaded, total):

            GLib.idle_add(
                self.download_progress,
                downloaded,
                total,
                filename,
                target
            )

        return callback

    # --------------------------------------------------
    # Vosk recognition test
    # --------------------------------------------------

    def on_vosk_test_clicked(self, button):

        if not self.selected_vosk:
            return

        if self.vosk_test_busy:
            return

        if self.installing:
            return

        if not os.path.isfile(APPLICATION_PATH):

            self.show_error(
                "MiceStTM speech recognition application "
                "not found:\n"
                + APPLICATION_PATH
            )

            return

        model_name = self.selected_vosk

        model_dir = os.path.join(
            VOSK_CACHE,
            model_name
        )

        # Check existing temporary model

        if os.path.isdir(model_dir):

            try:

                model_path = find_vosk_model(
                    model_dir
                )

                self.start_vosk_test(
                    model_path
                )

                return

            except Exception as error:

                log(
                    "Existing model invalid: "
                    + str(error)
                )

                shutil.rmtree(
                    model_dir,
                    ignore_errors=True
                )

        # Download model

        self.vosk_test_busy = True

        self.update_install_button()

        self.vosk_test_info.set_text(
            "Downloading Vosk model: "
            + model_name
        )

        self.vosk_test_progress.set_fraction(0)

        threading.Thread(
            target=self.vosk_test_worker,
            args=(model_name,),
            daemon=True
        ).start()

    def vosk_test_worker(self, model_name):

        try:

            callback = self.make_progress_callback(
                model_name + ".zip",
                (
                    self.vosk_test_progress,
                    self.vosk_test_info
                )
            )

            model_path = download_vosk_model(
                model_name,
                callback
            )

            GLib.idle_add(
                self.vosk_test_prepared,
                model_path,
                None
            )

        except Exception as error:

            log(
                "Vosk test error: " + str(error)
            )

            GLib.idle_add(
                self.vosk_test_prepared,
                None,
                str(error)
            )

    def vosk_test_prepared(
        self,
        model_path,
        error
    ):

        self.vosk_test_busy = False

        self.update_install_button()

        if error:

            self.vosk_test_info.set_text(
                "Model preparation failed."
            )

            self.show_error(error)

            return False

        self.vosk_test_progress.set_fraction(1)

        self.vosk_test_progress.set_text(
            "100%"
        )

        self.start_vosk_test(
            model_path
        )

        return False

    def start_vosk_test(self, model_path):

        try:

            if not os.path.isfile(
                os.path.join(
                    model_path,
                    "conf",
                    "model.conf"
                )
            ):

                raise RuntimeError(
                    "Invalid Vosk model path."
                )

            command = [

                "python3",

                APPLICATION_PATH,

                "--model",

                model_path

            ]

            log(
                "Starting speech recognition test."
            )

            log(
                "Model: " + model_path
            )

            launch_in_terminal(command)

            self.vosk_test_info.set_text(
                "Recognition test started.\n"
                "Click again to stop the running test."
            )

            self.status.set_text(
                "MiceStTM recognition test started."
            )

        except Exception as error:

            self.show_error(
                "Unable to start recognition test:\n"
                + str(error)
            )

    # --------------------------------------------------
    # Piper cache
    # --------------------------------------------------

    def get_voice_cache_directory(self, voice):

        voice_id = hashlib.sha256(
            voice["key"].encode()
        ).hexdigest()[:16]

        voice_dir = os.path.join(
            PIPER_CACHE,
            voice_id
        )

        os.makedirs(
            voice_dir,
            exist_ok=True
        )

        return voice_dir

    # --------------------------------------------------
    # Piper voice test
    # --------------------------------------------------

    def on_test_voice(self, button):

        if self.piper_busy:
            return

        if not self.selected_voice:
            return

        if not shutil.which("piper"):

            self.show_error(
                "Piper executable not found.\n"
                "Please install piper-tts first."
            )

            return

        text = self.test_text.get_text().strip()

        if not text:
            return

        self.piper_busy = True

        self.piper_stop.clear()

        self.voice_test_button.set_sensitive(False)

        self.voice_stop_button.set_sensitive(True)

        self.voice_progress.set_fraction(0)

        voice = self.selected_voice.copy()

        threading.Thread(
            target=self.piper_worker,
            args=(voice, text),
            daemon=True
        ).start()




    def piper_worker(
        self,
        voice,
        text,
        progress_target=None
    ):

        try:

            voice_dir = self.get_voice_cache_directory(
                voice
            )

            model = os.path.join(
                voice_dir,
                os.path.basename(voice["onnx"])
            )

            config = model + ".json"

            wav = os.path.join(
                voice_dir,
                "test.wav"
            )

            # ------------------------------------------
            # Select progress target
            # ------------------------------------------

            if progress_target is None:

                progress_target = (
                    self.voice_progress,
                    self.voice_status
                )

            progress, status = progress_target

            # ------------------------------------------
            # Helper for status updates
            # ------------------------------------------

            def set_status(message):

                GLib.idle_add(
                    status.set_text,
                    message
                )

            def reset_progress(message):

                GLib.idle_add(
                    progress.set_fraction,
                    0.0
                )

                GLib.idle_add(
                    progress.set_text,
                    message
                )

            # ------------------------------------------
            # Download Piper ONNX
            # ------------------------------------------

            log(
                "Preparing Piper voice: "
                + voice["key"]
            )

            set_status("Downloading voice model...")

            reset_progress("Starting download...")

            download_file(
                voice["url"],
                model,
                self.make_progress_callback(
                    os.path.basename(model),
                    progress_target
                )
            )

            if self.piper_stop.is_set():
                raise InterruptedError()

            # ------------------------------------------
            # Download Piper JSON
            # ------------------------------------------

            set_status(
                "Downloading voice configuration..."
            )

            reset_progress("Preparing configuration...")

            download_file(
                voice["json_url"],
                config,
                self.make_progress_callback(
                    os.path.basename(config),
                    progress_target
                )
            )

            if self.piper_stop.is_set():
                raise InterruptedError()

            # ------------------------------------------
            # Generate speech
            # ------------------------------------------

            set_status("Generating speech...")

            reset_progress("Generating audio...")

            log("Starting Piper.")

            process = subprocess.Popen(
                [
                    "piper",
                    "--model",
                    model,
                    "--output_file",
                    wav
                ],
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE
            )

            self.piper_process = process

            _, error = process.communicate(
                input=text.encode("utf-8")
            )

            self.piper_process = None

            if error:

                log(
                    error.decode(
                        "utf-8",
                        errors="replace"
                    )
                )

            if self.piper_stop.is_set():
                raise InterruptedError()

            if process.returncode != 0:

                raise RuntimeError(
                    "Piper failed:\n"
                    + error.decode(
                        "utf-8",
                        errors="replace"
                    )[-2000:]
                )

            if not os.path.isfile(wav):
                raise RuntimeError(
                    "Piper did not create an audio file."
                )

            if os.path.getsize(wav) == 0:
                raise RuntimeError(
                    "Generated WAV file is empty."
                )

            log("Audio generated: " + wav)

            # ------------------------------------------
            # Playback
            # ------------------------------------------

            player_entry = self.settings_entries.get(
                ("micesttm", "tts_player")
            )

            player_command = (
                player_entry.get_text().strip()
                if player_entry
                else self.config.get(
                    "micesttm",
                    "tts_player",
                    fallback="mpv"
                )
            )

            if not player_command:
                raise RuntimeError(
                    "No audio player configured."
                )

            import shlex

            playback_command = shlex.split(
                player_command
            )

            playback_command.append(wav)

            set_status("Playing preview...")

            reset_progress("Playing...")

            log(
                "Playing preview with configured player."
            )

            self.piper_playback = subprocess.Popen(
                playback_command
            )

            playback = self.piper_playback

            while playback.poll() is None:

                if self.piper_stop.is_set():

                    playback.terminate()
                    break

                time.sleep(0.1)

            self.piper_playback = None

            if self.piper_stop.is_set():
                raise InterruptedError()

            GLib.idle_add(
                self.piper_preview_finished,
                progress_target,
                "Preview completed.",
                False
            )


        except InterruptedError:

            self.piper_process = None
            self.piper_playback = None

            GLib.idle_add(
                self.piper_preview_finished,
                progress_target,
                "Preview stopped.",
                False
            )


        except Exception as error:

            log("Piper error: " + str(error))

            self.piper_process = None
            self.piper_playback = None

            GLib.idle_add(
                self.piper_preview_finished,
                progress_target,
                "Error: " + str(error),
                False
            )

    def piper_preview_finished(
        self,
        target,
        message,
        completed
    ):

        self.piper_busy = False

        progress, status = target

        status.set_text(message)

        if completed:

            progress.set_fraction(1.0)
            progress.set_text("100%")

        elif message == "Preview stopped.":

            progress.set_fraction(0.0)
            progress.set_text("Stopped")

        elif message.startswith("Error:"):

            progress.set_text("Failed")

        self.voice_stop_button.set_sensitive(False)

        self.update_install_button()

        return False



    def on_stop_voice(self, button):

        self.piper_stop.set()

        if self.piper_process:

            try:
                self.piper_process.terminate()
            except Exception:
                pass

        if self.piper_playback:

            try:
                self.piper_playback.terminate()
            except Exception:
                pass

        self.voice_status.set_text(
            "Stopping voice..."
        )

    # --------------------------------------------------
    # Installation
    # --------------------------------------------------

    def on_install(self, button):

        if self.installing:
            return

        if not self.selected_vosk:
            return

        if not self.selected_voice:
            return

        if self.piper_busy or self.vosk_test_busy:
            return

        dialog = Gtk.MessageDialog(
            transient_for=self.window,
            flags=0,
            message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.YES_NO,
            text="Install selected models?"
        )

        dialog.format_secondary_text(
            "The selected Vosk model and Piper voice "
            "will be installed in /opt/micesttm/."
        )

        response = dialog.run()
        dialog.destroy()

        if response != Gtk.ResponseType.YES:
            return

        self.installing = True

        self.install_button.set_sensitive(False)

        self.vosk_test_button.set_sensitive(False)

        self.voice_test_button.set_sensitive(False)

        vosk_name = self.selected_vosk

        voice = self.selected_voice.copy()

        self.progress.set_fraction(0)

        self.progress.set_text("0%")

        threading.Thread(
            target=self.install_worker,
            args=(vosk_name, voice),
            daemon=True
        ).start()

    # --------------------------------------------------
    # Installation worker
    # --------------------------------------------------

    def install_worker(
        self,
        vosk_name,
        voice
    ):

        try:

            # ------------------------------------------
            # Vosk
            # ------------------------------------------

            GLib.idle_add(
                self.install_progress,
                "Downloading Vosk model...",
                0.0
            )

            vosk_callback = self.make_progress_callback(
                vosk_name + ".zip",
                (
                    self.progress,
                    self.install_info
                )
            )

            vosk_path = download_vosk_model(
                vosk_name,
                vosk_callback
            )

            GLib.idle_add(
                self.install_progress,
                "Vosk model prepared.",
                0.35
            )

            # ------------------------------------------
            # Piper
            # ------------------------------------------

            voice_dir = self.get_voice_cache_directory(
                voice
            )

            onnx = os.path.join(
                voice_dir,
                os.path.basename(voice["onnx"])
            )

            config = onnx + ".json"

            GLib.idle_add(
                self.install_progress,
                "Downloading Piper voice model...",
                0.35
            )

            download_file(
                voice["url"],
                onnx,
                self.make_progress_callback(
                    os.path.basename(onnx),
                    (
                        self.progress,
                        self.install_info
                    )
                )
            )

            GLib.idle_add(
                self.install_progress,
                "Downloading Piper configuration...",
                0.50
            )

            download_file(
                voice["json_url"],
                config,
                self.make_progress_callback(
                    os.path.basename(config),
                    (
                        self.progress,
                        self.install_info
                    )
                )
            )

            GLib.idle_add(
                self.install_progress,
                "Piper voice prepared.",
                0.60
            )

            # ------------------------------------------
            # Language configuration
            # ------------------------------------------

            language_code = voice["code"][:2].lower()

            tesseract = get_tesseract_language(
                language_code
            )

            helper = os.path.join(
                os.path.dirname(
                    os.path.abspath(__file__)
                ),
                "install_helper.py"
            )

            if not os.path.isfile(helper):

                raise RuntimeError(
                    "install_helper.py not found:\n"
                    + helper
                )

            # ------------------------------------------
            # Installation command
            # ------------------------------------------

            command = [

                "pkexec",

                sys.executable,

                helper,

                "--vosk",
                vosk_path,

                "--vosk-name",
                vosk_name,

                "--piper",
                onnx,

                "--piper-json",
                config
            ]

            if not shutil.which("pkexec"):

                raise RuntimeError(
                    "pkexec not found. "
                    "Please install policykit-1."
                )

            GLib.idle_add(
                self.install_progress,
                "Waiting for administrator authorization...",
                0.60
            )

            log(
                "Starting privileged installation."
            )

            log(
                "Command: " + " ".join(command)
            )

            result = subprocess.run(
                command,
                check=False
            )

            if result.returncode != 0:

                raise RuntimeError(
                    "Installation cancelled or failed. "
                    f"Exit code: {result.returncode}"
                )

            GLib.idle_add(
                self.install_finished,
                "Installation completed successfully.",
                True
            )

        except Exception as error:

            log(
                "Installation error: " + str(error)
            )

            GLib.idle_add(
                self.install_finished,
                "Installation failed: " + str(error),
                False
            )

    # --------------------------------------------------
    # Installation progress
    # --------------------------------------------------

    def install_progress(
        self,
        message,
        fraction
    ):

        self.install_info.set_text(message)

        self.progress.set_fraction(
            fraction
        )

        self.progress.set_text(
            f"{fraction * 100:.1f}%"
        )

        return False

    def install_finished(
        self,
        message,
        success
    ):

        self.installing = False

        self.install_info.set_text(message)

        if success:

            self.progress.set_fraction(1.0)

            self.progress.set_text(
                "100%"
            )

        else:

            self.progress.set_text(
                "Failed"
            )

        self.status.set_text(message)

        self.update_install_button()

        return False

    # --------------------------------------------------
    # Shutdown
    # --------------------------------------------------

    def on_destroy(self, widget):

        log("Shutting down installer.")

        self.piper_stop.set()

        if self.piper_process:

            try:
                self.piper_process.terminate()
            except Exception:
                pass

        if self.piper_playback:

            try:
                self.piper_playback.terminate()
            except Exception:
                pass

        # IMPORTANT:
        # Do not delete /tmp/vosk or /tmp/piper.
        # Downloaded models must remain available
        # after the installer has been closed.

        Gtk.main_quit()


# --------------------------------------------------
# Main
# --------------------------------------------------

if __name__ == "__main__":

    log("Starting MiceStTM Installer.")

    app = MiceStTMInstaller()

    Gtk.main()
