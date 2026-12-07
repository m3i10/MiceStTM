
#!/usr/bin/env python3
# Version Dec'26 - Revised
#
# Original program: micesttm by m3i10
# Original author: m3i10
#
# Modifications retain reference to the original program.
#
# Original punctuation reference:
# https://github.com/oliverguhr/deepmultilingualpunctuation
#
# Original license conditions retained.

import ast
import sys
import os
import re
import json
import time
import queue
import shlex
import argparse
import configparser
import subprocess
import threading
import sounddevice as sd
import vosk
from math import sqrt

sys.path.append('/opt/micesttm/share')
import say
import my_watchdog

# ------------------------------------------------------------
# CONFIGURATION
# ------------------------------------------------------------

home_directory = os.path.expanduser("~")
config_file_path = os.path.join(home_directory, '.config/micesttm/micesttm.ini')
config = configparser.ConfigParser()

if not config.read(config_file_path):
    print("Configuration file not found:", config_file_path)
    sys.exit(1)

if 'micesttm' not in config:
    print("Missing section [micesttm]")
    sys.exit(1)

cfg = config['micesttm']

def get_config(name):
    value = cfg.get(name, fallback=None)
    if value is None or not value.strip():
        raise ValueError(f"Configuration entry missing: {name}")
    return value.strip()

try:
    muteSpeaker = get_config('muteSpeaker')
    unmuteSpeaker = get_config('unmuteSpeaker')
    signal = get_config('signal')
    tts_player = get_config('tts_player')
    wakewordini = get_config('wakeword')
    macro_path = get_config('macro_path')
    main_macro_file = get_config('main_macro_file')
    number_replace_file = get_config('number_replace_file')
    speech_replace_file = get_config('speech_replace_file')
    upper_word_list_file = get_config('upper_word_list_file')
    speech_mode_path = get_config('speech_model_path')
except Exception as e:
    print("Configuration error:", e)
    sys.exit(1)

macro_path = os.path.expanduser(macro_path.replace('$HOME', home_directory))

def expand_path(path):
    return os.path.expanduser(path.replace('$HOME', home_directory))

main_macro_file = os.path.join(macro_path, main_macro_file)
number_replace_file = os.path.join(macro_path, number_replace_file)
speech_replace_file = os.path.join(macro_path, speech_replace_file)
upper_word_list_file = os.path.join(macro_path, upper_word_list_file)

# ------------------------------------------------------------
# WATCHDOG
# ------------------------------------------------------------

my_watchdog.program_name(os.path.basename(__file__))

# ------------------------------------------------------------
# GLOBAL STATE
# ------------------------------------------------------------

dictation_mode = False
write_mode = False
ready_to_receive = False
listening = False
macro_file = main_macro_file
wait_window = 0.0
speech_wait_time = 0.0
old_message = ''
q = queue.Queue(maxsize=100)
queue_overflows = 0

# ------------------------------------------------------------
# CONFIGURATION RELOADER
# ------------------------------------------------------------

class ConfigReloader:
    def __init__(self):
        self.files = {}
        self.data = {}
        self.lock = threading.RLock()

    def load(self, name, filename, loader):
        try:
            stat = os.stat(filename)
            modified = (stat.st_mtime_ns, stat.st_size)
            with self.lock:
                if self.files.get(name) != modified:
                    new_data = loader(filename)
                    # Replace only after successful loading
                    self.data[name] = new_data
                    self.files[name] = modified
                    print(f"[CONFIG] {name} reloaded")
                return self.data.get(name)
        except Exception as e:
            print(f"[CONFIG] Error loading {name}: {e}")
            # Keep previous valid configuration
            return self.data.get(name)

config_reloader = ConfigReloader()

# ------------------------------------------------------------
# FILE LOADERS
# ------------------------------------------------------------

def load_replacement_file(filename):
    replacements = []
    with open(filename, 'r', encoding='utf-8') as file:
        for line in file:
            line = line.lower()[:-1]
            if '#' not in line:
                parts = line.split('(->)')
                if len(parts) > 1:
                    replacements.append((parts[0], parts[1]))
    return replacements

def load_uppercase_file(filename):
    with open(filename, 'r', encoding='utf-8') as file:
        return {
            line.strip().lower()
            for line in file
            if line.strip()
        }

# ------------------------------------------------------------
# MACRO FILE LOADER
# ------------------------------------------------------------

def load_macro_file(filename):
    macros = {}
    current_trigger = None
    current_commands = {
        'terminal_command': '',
        'intern_command': '',
        'tts': ''
    }

    def save_macro():
        if current_trigger is not None:
            macros[current_trigger] = [
                current_commands['terminal_command'],
                current_commands['intern_command'],
                current_commands['tts']
            ]

    with open(filename, 'r', encoding='utf-8') as file:
        for line_number, line in enumerate(file, 1):
            line = line.strip()
            # Empty lines
            if not line:
                continue
            # Full-line comments
            if line.startswith('#'):
                continue
            # Ignore unknown metadata and comments
            if line.startswith('category:'):
                continue
            if line.startswith('comment:'):
                continue
            # New trigger starts a new macro
            if line.startswith('trigger:'):
                save_macro()
                trigger_content = line.split(':', 1)[1].strip()
                if not trigger_content:
                    raise ValueError(f"Empty trigger at line {line_number}")
                current_trigger = ', '.join(
                    repr(part)
                    for part in trigger_content.split()
                )
                current_commands = {
                    'terminal_command': '',
                    'intern_command': '',
                    'tts': ''
                }
                continue
            # Ignore command fields before first trigger
            if current_trigger is None:
                continue
            # Read recognized fields
            if ':' not in line:
                continue
            key, value = line.split(':', 1)
            key = key.strip().lower()
            value = value.strip()
            if key in current_commands:
                current_commands[key] = value
            # Everything else is ignored

    # Save last macro
    save_macro()
    if not macros:
        raise ValueError(f"No macros found in {filename}")
    print(f"[CONFIG] Loaded {len(macros)} macros")
    return macros

# ------------------------------------------------------------
# ACTIVE CONFIGURATION
# ------------------------------------------------------------

macros = {}
number_replacements = []
speech_replacements = []
words = set()

def reload_configurations():
    global macros
    global number_replacements
    global speech_replacements
    global words

    new_macros = config_reloader.load('macros', macro_file, load_macro_file)
    new_numbers = config_reloader.load('numbers', number_replace_file, load_replacement_file)
    new_speech = config_reloader.load('speech', speech_replace_file, load_replacement_file)
    new_words = config_reloader.load('uppercase', upper_word_list_file, load_uppercase_file)

    if new_macros is not None:
        macros = new_macros
    if new_numbers is not None:
        number_replacements = new_numbers
    if new_speech is not None:
        speech_replacements = new_speech
    if new_words is not None:
        words = new_words

# ------------------------------------------------------------
# TEXT PROCESSING
# ------------------------------------------------------------

def replace_with_uppercase(match):
    word = match.group(0)
    if word.lower() in words:
        return word.capitalize()
    return word

# ------------------------------------------------------------
# PUNCTUATION
# ------------------------------------------------------------

def punctuation(text):
    try:
        sentences = re.split(r'([.!?])', text)
        result = []
        for i, sentence in enumerate(sentences):
            if i % 2 == 0:
                sentence = sentence.strip()
                if sentence:
                    sentence = sentence[0].upper() + sentence[1:]
                result.append(sentence)
            else:
                result.append(sentence + " ")
        return ''.join(result).strip()
    except Exception as e:
        print("Punctuation error:", e)
        return text

# ------------------------------------------------------------
# NUMBER REPLACEMENT
# ------------------------------------------------------------

def number_replace(speechtext):
    for old, new in number_replacements:
        speechtext = speechtext.lower().replace(old, new)
        speechtext = ' '.join(speechtext.split())
    speechtext = speechtext.replace(' .', '.')
    return speechtext.replace('. ', '.')

# ------------------------------------------------------------
# SPEECH REPLACEMENT
# ------------------------------------------------------------

def speech_replace(speechtext):
    try:
        for old, new in speech_replacements:
            if not old:
                continue
            speechtext = re.sub(
                r'(?<!\S)' + re.escape(old) + r'(?!\S)',
                lambda m: new,
                speechtext,
                flags=re.IGNORECASE
            )
        speechtext = speechtext.replace('{space}', ' ')
        speechtext = speechtext.replace('{->}', '(->)')
        speechtext = speechtext.replace('{delspace} ', '')
        speechtext = speechtext.replace(' {delspace}', '')
        speechtext = speechtext.replace('{delspace}', '')
        return speechtext
    except Exception as e:
        print("Speech replacement error:", e)
        return speechtext

# ------------------------------------------------------------
# MATHEMATICAL CALCULATOR
# ------------------------------------------------------------

import ast
import math

def safe_calculate(expression):
    allowed_operators = {
        ast.Add: lambda a, b: a + b,
        ast.Sub: lambda a, b: a - b,
        ast.Mult: lambda a, b: a * b,
        ast.Div: lambda a, b: a / b,
        ast.Pow: lambda a, b: a ** b,
        ast.Mod: lambda a, b: a % b
    }

    def evaluate(node):
        if isinstance(node, ast.Expression):
            return evaluate(node.body)
        if isinstance(node, ast.Constant):
            if isinstance(node.value, (int, float)):
                if not math.isfinite(node.value):
                    raise ValueError("Invalid number")
                return node.value
            raise ValueError("Invalid constant")
        if isinstance(node, ast.UnaryOp):
            value = evaluate(node.operand)
            if isinstance(node.op, ast.UAdd):
                return value
            if isinstance(node.op, ast.USub):
                return -value
            raise ValueError("Invalid unary operator")
        if isinstance(node, ast.BinOp):
            operator = type(node.op)
            if operator not in allowed_operators:
                raise ValueError("Invalid operator")
            left = evaluate(node.left)
            right = evaluate(node.right)
            if operator == ast.Pow:
                if abs(right) > 20:
                    raise ValueError("Exponent too large")
                if abs(left) > 1e10:
                    raise ValueError("Base too large")
            result = allowed_operators[operator](left, right)
            if not math.isfinite(result):
                raise ValueError("Invalid result")
            if abs(result) > 1e100:
                raise ValueError("Result too large")
            return result
        if isinstance(node, ast.Call):
            if (
                isinstance(node.func, ast.Name)
                and node.func.id == 'sqrt'
                and len(node.args) == 1
                and not node.keywords
            ):
                return math.sqrt(evaluate(node.args[0]))
            raise ValueError("Invalid function")
        raise ValueError("Invalid expression")

    tree = ast.parse(expression, mode='eval')
    return evaluate(tree)

def calculate_string(input_string):
    for i in range(1, 10):
        input_string = re.sub(
            r'(\d+)\s*\.\s*(\d+)\s*(\d+)?',
            lambda m: (
                f"{m.group(1)}.{m.group(2)}{m.group(3) if m.group(3) else ''}"
            ),
            input_string,
        )

    # Remove spaces between digits
    input_string = re.sub(r'(\d+)\s+', r'\1 ', input_string)
    input_string = re.sub(r'\s+(\d+)', r' \1', input_string)
    input_string = re.sub(r'\s*([\+\-\*/])\s*', r' \1 ', input_string)

    if input_string.find('*') > 0:
        input_string = '(' + input_string + ')'
    if input_string.find('+') > 0:
        input_string = '(' + input_string + ')'
    if input_string.find('/') > 0:
        input_string = '(' + input_string + ')'
    if input_string.find('-') > 0:
        input_string = '(' + input_string + ')'

    input_string = input_string.replace('+', ')+(')
    input_string = input_string.replace('*', ')*(')
    input_string = input_string.replace('-', ')-(')
    input_string = input_string.replace('/', ')/(')
    input_string = input_string.replace('1000', ')*1000')
    if input_string.find('1000') > 0:
        input_string = '(' + input_string
    input_string = re.sub(r'\s+', ' ', input_string).strip()
    input_string = input_string.replace(' 100', '*100 ')
    input_string = input_string.replace('1000*100', '1000+100')
    input_string = input_string.replace(' ', '+')
    input_string = input_string.replace('()', '')
    input_string = input_string.replace('+.+', '.')
    input_string = input_string.strip('+*')
    input_string = input_string.replace('++', '+')
    input_string = re.sub(r'\+\)', ')', input_string)
    input_string = input_string.replace('(*', '(')
    input_string = input_string.replace('+*+', '*')
    input_string = input_string.replace('()', '(1)')
    input_string = re.sub(r'√[\+\*]+', '√', input_string)
    input_string = re.sub(r'√(.+)', r'sqrt(\1)', input_string)

    print('input string: ' + input_string)
    value = round(safe_calculate(input_string), 7)
    return value

# ------------------------------------------------------------
# KEYBOARD OUTPUT
# ------------------------------------------------------------

def writekey(text):
    print("WRITEKEY INPUT:", repr(text))
    subprocess.run(
        [
            "xdotool",
            "type",
            "--clearmodifiers",
            "--delay",
            "50",
            "--",
            text
        ],
        check=False
    )

# ------------------------------------------------------------
# TRIGGER PROCESSING
# ------------------------------------------------------------

def Check_trigger(trigger_words, speechtext):
    try:
        errsaytword = trigger_words.lower()
        trigger_words = eval("[" + trigger_words.lower() + "]")
        trigger_patterns = ''.join(f'(?=.*\\b({word})\\b)' for word in trigger_words)
        triggertext = r'^(?=.*\b)(?=.*\b){}'.format(trigger_patterns)
        trigger_words = str(trigger_words).translate(str.maketrans("", "", "[]'().*,"))
        trigger_words = trigger_words.replace("|", " ")

        if re.search(triggertext, speechtext.lower()):
            max_pos = max(
                (
                    speechtext.lower().find(word)
                    for word in trigger_words.split()
                    if speechtext.lower().find(word) >= 0
                ),
                default=0
            )
            last_trigger_pos = max_pos
            return speechtext[last_trigger_pos + len(speechtext[last_trigger_pos:].split()[0]):].strip()
        else:
            return "none"
    except:
        print('')
        print('*****************************')
        print('Error: in ' + macro_file)
        print('input error in:')
        print(errsaytword)
        os.system(unmuteSpeaker)
        os.system(tts_player + ' ' + signal + ' &')
        print(tts_player + ' ' + signal + ' &')
        time.sleep(0.2)
        os.system(tts_player + ' ' + signal + ' &')
        os.system("echo Error in the macro list! " + macro_file + "! in Line" + errsaytword + " >error.txt")
        print('*****************************')
        print('')
    return "none"

# ------------------------------------------------------------
# PLACEHOLDER REPLACEMENT
# ------------------------------------------------------------

def replace_placeholders(text, spoken_text, spoken_number, spoken_numeral):
    text = text.replace('{last_spoken_text}', spoken_text)
    text = text.replace('{last_spoken_number}', spoken_number)
    text = text.replace('{last_spoken_numeral}', spoken_numeral)
    return text

# ------------------------------------------------------------
# SHELL COMMAND EXECUTION
# ------------------------------------------------------------

def execute_command(command):
    if not command:
        return
    try:
        subprocess.Popen(
            command,
            shell=True,
            start_new_session=True
        )
    except Exception as e:
        print("Command execution error:", e)

# ------------------------------------------------------------
# MACRO PROCESSING
# ------------------------------------------------------------

def load_macro(speechtext):
    global dictation_mode
    global write_mode
    global macro_file
    global macros

    # Reload active macro file and replacement files
    reload_configurations()
    sh = macros

    # IMPORTANT:
    # Macros are processed in file order.
    # Only the FIRST matching trigger is executed.

    for triggertext in list(sh):
        last_spoken_number = "1"
        last_spoken_numeral = "1"

        try:
            last_spoken_text = Check_trigger(triggertext, speechtext)
            if last_spoken_text == "none":
                continue

            # Restore punctuation spacing
            for zeichen in ".,;:?(":
                last_spoken_text = last_spoken_text.replace(' ' + zeichen, zeichen)

            terminal_command = sh[triggertext][0]
            intern_command = sh[triggertext][1]
            tts = sh[triggertext][2]

            # ------------------------------------------------
            # INTERNAL COMMAND CHECK
            # ------------------------------------------------

            intern_command_list = 'repeat calc spell puncture'
            find_cmd = 0

            for cmd_list in intern_command_list.split():
                if cmd_list in intern_command or intern_command == "":
                    find_cmd += 1

            # Switch to another macro file
            if find_cmd == 0:
                new_macro_file = os.path.join(macro_path, intern_command)
                macro_file = new_macro_file
                dictation_mode = True

                # Load new macro file immediately
                reload_configurations()

            # Main macro file disables dictation
            if macro_file == main_macro_file:
                dictation_mode = False

            # ------------------------------------------------
            # WRITE MODE
            # ------------------------------------------------

            change_numbers = False

            if "write" in intern_command:
                write_mode = True

            if "spell" in intern_command:
                last_spoken_text = last_spoken_text.replace(' ', '')

            print(last_spoken_text)
            print("dictation_mode:", dictation_mode)
            print("write_mode:", write_mode)

            # ------------------------------------------------
            # NUMBER AND TEXT PROCESSING
            # ------------------------------------------------

            change_numbers = False
            needs_number = any(
                placeholder in text
                for text in (tts, terminal_command, intern_command)
                for placeholder in (
                    '{last_spoken_number}',
                    '{last_spoken_numeral}',
                    'repeat'
                )
            )

            if needs_number:
                change_numbers = True
                speechtext_number = number_replace(speechtext)

                try:
                    last_spoken_number = re.sub(
                        r'[a-zA-ZäüöÄÜÖß]',
                        '',
                        speechtext_number
                    ).strip('+').strip('*')

                    last_spoken_numeral = re.sub(
                        r'[a-zA-ZüöäöÖÄÜß ]',
                        '',
                        speechtext_number
                    ).strip('+').strip('*')

                    if last_spoken_number:
                        last_spoken_number = str(calculate_string(last_spoken_number))

                except Exception as e:
                    print("Number calculation error:", e)

            # Text replacement is always performed
            # Keep original spaces during dictation
            if "write" in intern_command:
                pass
            else:
                last_spoken_text = speech_replace(last_spoken_text)

            if "puncture" in intern_command and "write" not in intern_command:
                if (
                    "{nopuncture}" not in last_spoken_text
                    and len(last_spoken_text) > 3
                ):
                    last_spoken_text = punctuation(last_spoken_text)

                    # Keep original spaces during dictation
                    if "write" in intern_command:
                        pass
                    else:
                        last_spoken_text = speech_replace(last_spoken_text)

            # ------------------------------------------------
            # PLACEHOLDERS
            # ------------------------------------------------

            tts = replace_placeholders(
                tts,
                last_spoken_text,
                last_spoken_number,
                last_spoken_numeral
            )

            terminal_command = replace_placeholders(
                terminal_command,
                last_spoken_text,
                last_spoken_number,
                last_spoken_numeral
            )

            # ------------------------------------------------
            # EXECUTION
            # ------------------------------------------------

            print("Command is found")
            print("Output:")
            print(terminal_command)
            print(intern_command)

            execute_command(unmuteSpeaker)

            try:
                repeats = int(last_spoken_number)
                repeats = max(0, min(repeats, 100))
            except Exception:
                repeats = 1

            if intern_command == 'repeat':
                for i in range(repeats):
                    time.sleep(0.03)
                    print(terminal_command)
                    if terminal_command:
                        execute_command(terminal_command)
            else:
                print("tts:")
                print(tts)
                print("tts end")
                print(terminal_command)

                if terminal_command:
                    execute_command(terminal_command)

                execute_command(unmuteSpeaker)

                if tts:
                    try:
                        if change_numbers:
                            say.raw(tts)
                        else:
                            say.cache(tts)
                    except Exception as e:
                        print("TTS error:", e)

            print()
            print("Var:")
            print(last_spoken_text)
            print(last_spoken_number)
            print(str(dictation_mode) + ' ' + macro_file)

            if dictation_mode:
                time.sleep(2)

            # IMPORTANT:
            # Stop immediately after the first matching trigger.
            return True

        except Exception as e:
            print()
            print("*****************************")
            print("Macro execution error")
            print("File:", macro_file)
            print("Trigger:", triggertext)
            print("Error:", e)
            print("*****************************")

            # Do not execute another macro after an execution error.
            return False

    # --------------------------------------------------------
    # WRITE MODE
    # --------------------------------------------------------

    if write_mode:
        if (
            "{nopuncture}" not in speechtext
            and len(speechtext) > 3
        ):
            speechtext = speech_replace(speechtext)
            speechtext = punctuation(speechtext)

        speechtext = speechtext.replace('{nopuncture}', '')
        writekey(speech_replace(speechtext))
        return True

    return False

# ------------------------------------------------------------
# SPEECH CONVERSION
# ------------------------------------------------------------

def speech_conversion(message):
    global ready_to_receive
    global wait_window
    global speech_wait_time
    global listening

    speech_text = message

    if load_macro(speech_text):
        ready_to_receive = False
        wait_window = time.time()
        speech_wait_time = time.time()
        listening = False

# ------------------------------------------------------------
# AUDIO CALLBACK
# ------------------------------------------------------------

def callback(indata, frames, time_info, status):
    global queue_overflows

    if status:
        print("Audio status:", status)

    try:
        q.put_nowait(bytes(indata))
    except queue.Full:
        queue_overflows += 1

        # Drop oldest audio block
        try:
            q.get_nowait()
        except queue.Empty:
            pass

        try:
            q.put_nowait(bytes(indata))
        except queue.Full:
            pass

        if queue_overflows % 100 == 0:
            print("WARNING: Audio queue overflow:", queue_overflows)

# ------------------------------------------------------------
# AUDIO QUEUE
# ------------------------------------------------------------

def clear_audio_queue():
    while True:
        try:
            q.get_nowait()
        except queue.Empty:
            break

# ------------------------------------------------------------
# ARGUMENT PARSER
# ------------------------------------------------------------

def int_or_str(text):
    try:
        return int(text)
    except ValueError:
        return text

parser = argparse.ArgumentParser(
    description="micesttm speech recognition"
)

parser.add_argument(
    '-l',
    '--list-devices',
    action='store_true',
    help='Show audio devices'
)

parser.add_argument(
    '-f',
    '--filename',
    type=str,
    metavar='FILENAME',
    help='Audio file to store recording to'
)

parser.add_argument(
    '-m',
    '--model',
    type=str,
    metavar='MODEL_PATH',
    help='Path to Vosk model'
)

parser.add_argument(
    '-w',
    '--wakeword',
    type=str,
    metavar='WAKEWORD',
    help='Wakeword'
)

parser.add_argument(
    '-d',
    '--device',
    type=int_or_str,
    help='Input device'
)

parser.add_argument(
    '-r',
    '--samplerate',
    type=int,
    help='Sampling rate'
)

args = parser.parse_args()

if args.list_devices:
    print(sd.query_devices())
    sys.exit(0)

if args.wakeword is None:
    args.wakeword = wakewordini

print("Wakeword:", args.wakeword)

# ------------------------------------------------------------
# MODEL INITIALIZATION
# ------------------------------------------------------------

if args.model is None:
    args.model = speech_mode_path

if not os.path.exists(args.model):
    print("Please download a Vosk model from:")
    print("https://alphacephei.com/vosk/models")
    sys.exit(1)

if args.samplerate is None:
    device_info = sd.query_devices(args.device, 'input')
    args.samplerate = int(device_info['default_samplerate'])

print("Loading Vosk model...")

try:
    model = vosk.Model(args.model)
except Exception as e:
    print("Vosk model error:", e)
    sys.exit(1)

# ------------------------------------------------------------
# INITIAL CONFIGURATION LOAD
# ------------------------------------------------------------

reload_configurations()

if not macros:
    print("ERROR: No valid macros loaded!")
    sys.exit(1)

# ------------------------------------------------------------
# RECORDING FILE
# ------------------------------------------------------------

dump_fn = None

if args.filename:
    dump_fn = open(args.filename, "wb")

# ------------------------------------------------------------
# MAIN SPEECH RECOGNITION
# ------------------------------------------------------------

try:
    rec = vosk.KaldiRecognizer(
        model,
        args.samplerate
    )

    print()
    print("Speech recognition started")
    print("Wakeword:", args.wakeword)
    print("Samplerate:", args.samplerate)
    print("Macro file:", macro_file)
    print()

    with sd.RawInputStream(
        samplerate=args.samplerate,
        blocksize=8000,
        device=args.device,
        dtype='int16',
        channels=1,
        callback=callback
    ):
        ready_to_receive = False
        listening = False
        wait_window = 0.0
        speech_wait_time = 0.0
        old_message = ''

        # ----------------------------------------------------
        # CONTINUOUS LISTENING
        # ----------------------------------------------------

        while True:
            data = q.get()
            current_time = time.time()

            # ------------------------------------------------
            # RELOAD CONFIGURATION
            # ------------------------------------------------

            # Check modification times continuously.
            # Files are only read again when modified.

            reload_configurations()

            # ------------------------------------------------
            # WAKEUP TIMEOUT
            # ------------------------------------------------

            if (
                current_time - wait_window > 10
                and ready_to_receive
            ):
                ready_to_receive = False
                wait_window = current_time
                listening = False
                os.system(unmuteSpeaker)

            # ------------------------------------------------
            # DICTATION MODE
            # ------------------------------------------------

            if dictation_mode:
                ready_to_receive = True

            # ------------------------------------------------
            # VOSK FINAL RESULT
            # ------------------------------------------------

            if rec.AcceptWaveform(data):
                result = json.loads(rec.Result())
                speech_text = result.get("text", "")

                if (
                    ready_to_receive
                    and speech_text
                ):
                    print("Recognized:", speech_text)
                    speech_conversion(speech_text)

            # ------------------------------------------------
            # PARTIAL RESULT
            # ------------------------------------------------

            else:
                message = json.loads(
                    rec.PartialResult()
                ).get("partial", "")

                if old_message != message:
                    if message:
                        print(message)
                    speech_wait_time = time.time()

                old_message = message

                # ------------------------------------------------
                # WAKEWORD DETECTION
                # ------------------------------------------------

                if args.wakeword.lower() in message.lower():
                    print("Wakeword detected:", args.wakeword)

                    macro_file = main_macro_file
                    dictation_mode = False
                    write_mode = False

                    reload_configurations()

                    os.system(tts_player + ' ' + signal)
                    time.sleep(0.5)
                    os.system(muteSpeaker)

                    ready_to_receive = True
                    listening = True
                    wait_window = time.time()
                    speech_wait_time = time.time()

                    rec.Reset()
                    continue

                # ------------------------------------------------
                # AUTOMATIC END OF SPEECH
                # ------------------------------------------------

                if (
                    time.time() - speech_wait_time > 2
                    and ready_to_receive
                    and message
                ):
                    print("Recognized partial:", message)
                    speech_conversion(message)
                    rec.Reset()

            # ------------------------------------------------
            # SAVE AUDIO
            # ------------------------------------------------

            if dump_fn is not None:
                dump_fn.write(data)

            # ------------------------------------------------
            # WATCHDOG
            # ------------------------------------------------

            if my_watchdog.check_twice_started():
                print()
                print("Speech recognition is being terminated!")
                time.sleep(1)
                break

except KeyboardInterrupt:
    print()
    print("Speech recognition stopped by user.")

except Exception as e:
    print()
    print("*****************************")
    print(
        "Speech recognition error:",
        type(e).__name__,
        str(e)
    )
    print("*****************************")

finally:
    if dump_fn is not None:
        dump_fn.close()

    print()
    print("Speech recognition terminated.")
