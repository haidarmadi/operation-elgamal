# Operation ElGamal

## Web version (recommended)

Open **index.html** through a web server, for example GitHub Pages. The page starts
Python inside the browser (Pyodide) and runs the game files below unchanged, so it
works on any laptop or phone with no installation. The **Share** button shows a QR
code of the page's address for the audience.

To try it on your own computer:

```
py -m http.server 8000
```

then open http://localhost:8000 in a browser. (Opening index.html by double-clicking
does not work, because browsers block loading the .py files from disk.)

Add `?presenter` to the address (for example `.../index.html?presenter`) to start with
every mission unlocked, or use the **Presenter mode** button.

| File | What it is |
|---|---|
| `index.html`, `styles.css`, `learn.css`, `manifest.webmanifest` | the page and its styles |
| `app.js` | home, mission map, Eve's missions, results |
| `learn.js` | the Learn ElGamal tutorial |
| `roles.js` | Alice's and Bob's missions |
| `qrcode.js` | QR code for the Share button |
| `bridge.py` | connects the web page to `game_engine.py`; no cryptography of its own |
| `role_bridge.py` | connects Alice's and Bob's missions (and the end of Giant Numbers) to `key_generation.py`, `encryption.py`, `decryption.py` and `attacker.py`; no cryptography of its own |

All of these files (and the game's `.py` files) sit in the same folder as `index.html`.

### What is in the web version

**Learn ElGamal** is four short steps, nine speech bubbles in all: the big idea and
clock math, Bob makes his keys, Alice locks and Bob unlocks (side by side), and can
Eve break it. The small numbers can still be changed on every step.

**Missions** starts with "Who do you want to be?":

| Character | Missions |
|---|---|
| Alice, the sender | 1 Lock a message (work out c₁, Z and c₂ on the 23-hour clock) · 2 Never the same twice (why a fresh k matters) · 3 A real letter (type any text, lock it with a 3072-bit key) |
| Bob, the receiver | 1 Make your keys (pick x, work out y) · 2 Open a letter (Z = c₁ˣ, the undo number Z⁻¹, then m) · 3 Real-size keys (make 3072-bit keys, open Alice's letter) |
| Eve, the attacker | 1 Tiny Numbers · 2 Computer Power · 3 Giant Numbers · Bonus The Super Lock |

In Alice's and Bob's small-clock missions each step is a choice of four answers. A
wrong answer explains the mistake, and **Show me how** works the step out (it costs a
star). Every right answer comes from the group's Python code through `role_bridge.py`.
The keys Bob makes in "Make your keys" are used in Alice's missions and in "Open a letter".

**Giant Numbers** ends with a second lesson: Eve can't read a 3072-bit letter, but plain
ElGamal is *malleable*, so she can still change it. Alice locks the number 100 (coins
to pay Eve) with Bob's real key from the mission, Eve multiplies c₂ by 100 on the way
(`maul_ciphertext` in `attacker.py`, no key needed), and Bob opens it as 10,000 with no
warning. This sets up the bonus, where AES-GCM's tag catches any change.

Level 2 of the team guide (Bigger Numbers, the "multiple of 7" clue) is not shown in the
web version; Computer Power unlocks straight after Tiny Numbers. `missions.py` is
unchanged. To bring Level 2 back, add `2` to `EVE_MISSIONS` near the top of `app.js`.

## Desktop version (Tkinter)


Five quick steps, about 5 minutes the first time.

## 1. Put the files in one folder

Download `operation-elgamal.zip` and unzip it, or copy these 9 files into one folder (for example `Desktop/operation-elgamal`):

| File | What it is |
|---|---|
| `key_generation.py`, `encryption.py`, `decryption.py`, `hybrid_encryption.py`, `hybrid_decryption.py` | the backend (unchanged) |
| `missions.py`, `attacker.py`, `game_engine.py` | game rules |
| `gui.py` | the game window (run this one) |

`test_game_logic.py` and `test_game_engine.py` are optional (tests).
The files import each other by name, so **they must sit in the same folder, not in subfolders**.

## 2. Check that Python is installed

You need Python 3.8 or newer (3.11 or 3.12 recommended). Open a terminal (see step 3) and type:

- Windows: `py --version`
- macOS: `python3 --version`

If that fails, install Python from https://www.python.org/downloads/.
On Windows, tick **"Add python.exe to PATH"** on the first screen of the installer.
The python.org installers already include Tkinter, the window toolkit the game uses.

## 3. Open a terminal in the game folder

- **Windows:** open the folder in File Explorer, click the address bar, type `cmd` and press Enter.
- **macOS:** right-click the folder in Finder and choose **New Terminal at Folder**.
  (If you don't see it: open Terminal, type `cd ` with a space, drag the folder into the window, press Enter.)

## 4. Install the two extra packages (once)

- `cryptography`: the bonus mission and the last Learn page use AES-GCM from it.
- `pillow`: draws the shapes and portraits with smooth edges. Without it the game still runs, with plainer graphics.

- Windows: `py -m pip install cryptography pillow`
- macOS: `python3 -m pip install cryptography pillow`

## 5. Start the game

- Windows: `py gui.py`
- macOS: `python3 gui.py`

(On some Windows setups the command is `python` instead of `py`.)

### Options

| Command | What it does |
|---|---|
| `py gui.py` | main menu; missions unlock one by one |
| `py gui.py --teacher` | every mission unlocked, for rehearsals and the live demo (`--presenter` works too) |
| `py gui.py --level 4` | opens straight on Mission 4 (5 = bonus); turns on teacher mode |
| `py gui.py --learn` | opens straight on the Learn ElGamal lessons |
| `py gui.py --zoom 1.2` | bigger everything, for a projector |

Use `python3` instead of `py` on macOS. Teacher mode can also be switched on from the main menu.

### Keys while playing

- **F11**: full screen. **Esc**: leave full screen.
- **Ctrl +** / **Ctrl −** (Cmd on macOS): bigger or smaller. **Ctrl 0** resets it.
- Teacher mode: **1** to **5** jump to a mission.

## What is in the game

The main menu has two big buttons.

**Play the missions.** You are Eve the spy. Each mission is a short story: Bob, Alice or Eve says one thing in a speech bubble, and there is one big button to press. Wrong guesses just get an "Oops!" bubble. Each mission ends with stars (hints cost a star) and a one-line lesson.

| Mission | Team guide level | What happens |
|---|---|---|
| 1 Tiny Numbers | Level 1 · Rookie | Eve tests four possible secrets, then opens the letter |
| 2 Bigger Numbers | Level 2 · Agent | 465 secrets; the Hint shows Bob's leaked note |
| 3 Computer Power | Level 3 · Specialist | Eve's computer tests 65,061 secrets in a few milliseconds |
| 4 Giant Numbers | Level 4 · Master | real 3,072-bit keys; testing them all would take about 10⁹⁰⁵ years |
| Bonus The Super Lock | Hybrid bonus | ElGamal + HKDF + AES-GCM; Eve changes one letter and Bob's seal check catches it |

**Show me the math** (top right in every mission) opens a side panel with the real numbers: p, g, y, the ciphertext, Eve's notebook, the brute-force numbers and the team-guide hints. It stays closed unless you ask for it.

**Results** shows your stars, a chart of how long Eve would need for each mission's key size, and what Eve learned.

**Learn how ElGamal works.** Seven short pages, each explained by Alice, Bob or Eve, with small numbers you can change:

1. The big idea: a public lock and a secret key
2. Clock math: press × g and watch the hand jump around a p-hour clock
3. Bob makes his keys: pick x, see y = g^x mod p worked out
4. Alice locks a message: pick m and k, see c1, the mask and c2
5. Bob unlocks it: the same mask from c1^x, the "undo" number, and m comes back ✓
6. Can Eve break it? Eve tests every x; tiny clock vs. real 3,072-bit keys
7. Hybrid ElGamal: the super lock, with real keys (lock, change one letter, Bob opens it) and why plain ElGamal has no seal

The Learn numbers use the same formulas as the backend; with p = 23, g = 5, x = 6, m = 9, k = 3 they give exactly what `encryption.py` and `decryption.py` give.

## Run the tests (optional)

```
py -m unittest test_game_logic test_game_engine
```

All 58 should pass.

## If something goes wrong

| Message | Fix |
|---|---|
| `No module named 'key_generation'` (or another game file) | A file is missing or in another folder. Put all 9 files together and run `gui.py` from that folder. |
| `Tkinter is missing` | Install Python from python.org. On macOS with Homebrew: `brew install python-tk`. On Ubuntu: `sudo apt install python3-tk`. |
| "The bonus mission needs one extra package" | Run step 4, then restart the game. |
| `'py' is not recognized` | Try `python gui.py`, or reinstall Python with "Add python.exe to PATH" ticked. |
| The window is too big or the text is too small | Ctrl − / Ctrl +, or F11 for full screen. The game picks a size that fits your screen when it starts. |

## The 5-minute live demo

Start with `py gui.py --teacher` so nothing is locked. The button for the next step is always the big one at the bottom.

| Time | Screen | Click |
|---|---|---|
| 0:00 | Menu | **Learn how ElGamal works**, then **Next** to Clock math |
| 0:10 | Learn 2 to 5 | Press **× 5** a few times. **Next**: Bob's keys, press **Random**. **Next**: Alice locks, change m. **Next**: Bob unlocks, point at the ✓. Then **Play the missions** (top right) |
| 1:20 | Mission 1 | **Next**, **Send it**, **Try 4** (Oops), **Try 6**, **Open the letter**, **Finish the mission**, **Next mission** |
| 1:50 | Mission 2 | **Next**, **Send it**, **Hint** (Bob's note), **Try 126**, **Open the letter**. Optional: **Show me the math**. **Finish**, **Next mission** |
| 2:30 | Mission 3 | **Next**, **Send it**, **Let the computer try**. Point at the counter and the time (a few milliseconds). **Finish**, **Next mission** |
| 3:00 | Mission 4 | **Make Bob's keys**, **Next**, type a message, **Lock & send**, **Bob opens it**, **Next**, **Let the computer try** (about 10⁹⁰⁵ years). **Finish**, **Bonus mission** |
| 3:50 | Bonus | **Make Bob's keys**, **Next**, **Lock & send the letter**, **Bob opens it**, **Next**, **Change one letter**, **Bob opens it** (seal broken). **Finish**, **See your results** |
| 4:30 | Results | the key size vs. time chart and what Eve learned |
