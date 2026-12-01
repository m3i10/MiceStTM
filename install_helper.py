#!/usr/bin/env python3
# MiceStTM privileged installation helper
import os
import sys
import shutil
import argparse
import re

# --------------------------------------------------
# Configuration
# --------------------------------------------------

MODEL_DIR = "/opt/micesttm/model"
VOICE_DIR = "/opt/micesttm/voice"

TEMP_PREFIX = "/tmp"



# --------------------------------------------------
# Validate temporary paths
# --------------------------------------------------

def validate_temp_path(path):

    real_path = os.path.realpath(path)

    temp_root = os.path.realpath(TEMP_PREFIX)

    if not real_path.startswith(temp_root + os.sep):

        raise RuntimeError(
            "Invalid temporary installation path: "
            + real_path
        )

    if not os.path.exists(real_path):

        raise RuntimeError(
            "Temporary source does not exist: "
            + real_path
        )

    return real_path


# --------------------------------------------------
# Validate model names
# --------------------------------------------------

def validate_model_name(name):

    if not re.fullmatch(
        r"[a-zA-Z0-9_.-]+",
        name
    ):

        raise RuntimeError(
            "Invalid Vosk model name."
        )

    return name


# --------------------------------------------------
# Install model directory
# --------------------------------------------------

def install_model(source, destination):

    print("[INSTALL] Installing Vosk model...")
    print("[INSTALL] Source:", source)
    print("[INSTALL] Destination:", destination)

    if os.path.exists(destination):

        print(
            "[INSTALL] Removing previous Vosk model..."
        )

        shutil.rmtree(destination)

    shutil.move(
        source,
        destination
    )

    print("[INSTALL] Vosk model installed.")


# --------------------------------------------------
# Install individual files
# --------------------------------------------------

def install_file(source, destination):

    if os.path.exists(destination):

        print(
            "[INSTALL] Replacing:",
            destination
        )

        os.remove(destination)

    shutil.move(
        source,
        destination
    )

    print(
        "[INSTALL] File installed:",
        destination
    )


# --------------------------------------------------
# Main installation
# --------------------------------------------------

def main():

    parser = argparse.ArgumentParser(
        description="MiceStTM model installation helper"
    )

    parser.add_argument(
        "--vosk",
        required=True
    )

    parser.add_argument(
        "--vosk-name",
        required=True
    )

    parser.add_argument(
        "--piper",
        required=True
    )

    parser.add_argument(
        "--piper-json",
        required=True
    )


    args = parser.parse_args()

    try:

        print()
        print("=" * 55)
        print("MiceStTM MODEL INSTALLATION")
        print("=" * 55)

        # Validate arguments

        vosk_name = validate_model_name(
            args.vosk_name
        )

        vosk_source = validate_temp_path(
            args.vosk
        )

        piper_source = validate_temp_path(
            args.piper
        )

        json_source = validate_temp_path(
            args.piper_json
        )


        # Validate Vosk model

        print("[CHECK] Checking Vosk model...")

        if not os.path.isdir(vosk_source):

            raise RuntimeError(
                "Vosk model directory not found."
            )

        model_conf = os.path.join(
            vosk_source,
            "conf",
            "model.conf"
        )

        if not os.path.isfile(model_conf):

            raise RuntimeError(
                "Invalid Vosk model: model.conf missing."
            )

        # Validate Piper model

        print("[CHECK] Checking Piper model...")

        if not piper_source.endswith(".onnx"):

            raise RuntimeError(
                "Invalid Piper ONNX model."
            )

        if not os.path.isfile(piper_source):

            raise RuntimeError(
                "Piper ONNX file not found."
            )

        if not os.path.isfile(json_source):

            raise RuntimeError(
                "Piper JSON configuration not found."
            )

        if os.path.dirname(piper_source) != os.path.dirname(json_source):

            raise RuntimeError(
                "Piper ONNX and JSON must be in the same directory."
            )


        # Create installation directories

        print("[INSTALL] Preparing directories...")

        os.makedirs(
            MODEL_DIR,
            exist_ok=True
        )

        os.makedirs(
            VOICE_DIR,
            exist_ok=True
        )

        # Install Vosk

        vosk_destination = os.path.join(
            MODEL_DIR,
            vosk_name
        )

        install_model(
            vosk_source,
            vosk_destination
        )

        # Install Piper

        piper_destination = os.path.join(
            VOICE_DIR,
            os.path.basename(piper_source)
        )

        json_destination = (
            piper_destination + ".json"
        )

        install_file(
            piper_source,
            piper_destination
        )

        install_file(
            json_source,
            json_destination
        )

        # Verify installation

        print("[CHECK] Verifying installation...")

        if not os.path.isfile(
            os.path.join(
                vosk_destination,
                "conf",
                "model.conf"
            )
        ):

            raise RuntimeError(
                "Installed Vosk model verification failed."
            )

        if not os.path.isfile(piper_destination):

            raise RuntimeError(
                "Installed Piper model verification failed."
            )

        if not os.path.isfile(json_destination):

            raise RuntimeError(
                "Installed Piper JSON verification failed."
            )

        # Finished

        print()
        print("=" * 55)
        print("INSTALLATION COMPLETED SUCCESSFULLY")
        print("=" * 55)

        print("Vosk:")
        print(vosk_destination)

        print()
        print("Piper:")
        print(piper_destination)

        print()

        return 0

    except Exception as error:

        print()
        print("=" * 55)
        print("INSTALLATION FAILED")
        print("=" * 55)

        print(
            "Error:",
            str(error),
            file=sys.stderr
        )

        return 1


# --------------------------------------------------
# Main entry point
# --------------------------------------------------

if __name__ == "__main__":

    sys.exit(main())
