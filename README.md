# PantryPilot

Take a photo of a food package. The app reads the date, tells you what kind of date it is, and keeps a list of the food you have at home. You can also ask questions about date labels and your pantry.

Team project for CSYE 7380, Theory and Practical Applications of AI Generative Modeling (Northeastern University, Fall 2026).

Some parts of PantryPilot were built with help from AI coding tools.

## What the app does

- **Home:** shows how many items need using soon, the 3 soonest dates, and a short tip about date labels.
- **Scan:** take or choose a photo. The app fills in the date and the label type (Use by / Expires, Best before, Sell by, Made on). You review it and save. Below the buttons, a VAE makes example date pictures on the spot.
- **Pantry:** all your items, soonest date first, with days left. Edit or delete any item. Items are saved in a SQLite database on the laptop.
- **Assistant:** ask things like "What does best before mean?" or "When does my yogurt expire?". Google Gemini answers using your pantry list. It never says a food is safe to eat.

It is one web page served by the laptop. Any phone on the same Wi-Fi can open it, in light or dark mode.

## How a scan works

1. RapidOCR finds every line of text on the photo.
2. A small CNN scores each line: how likely is it the date?
3. The 3 best lines are read, and lines that look like a date are kept.
4. BERT reads the date line and the 3 lines near it, and picks the label type.
5. Simple rules in `backend/dates.py` turn it into a date (YYYY-MM-DD) and pick the expiry date over a made-on date.

When the app is not sure, it still fills in its best guess and marks it for review:

| The package shows | The app fills in |
|---|---|
| A date that can be read two ways, like 05/06/27 | the one still to come (or the latest, if both passed) |
| Month and day only, like BEST BY JUN 12 | the next June 12 |
| Month and year only, like 05/2027 | the last day of that month |
| Two dates, like MFG and EXP | the later one, the expiry date |
| A date with no label word | label "Use by / Expires" |
| Nothing readable | nothing; retake the photo or enter it manually |

The user always reviews the details and saves. Dates printed sideways are usually missed.

## AI parts (course topics)

All 4 course topic groups, using 5 models.

| Topic | What we used | Where |
|---|---|---|
| Feedforward networks | CNN that finds the date line | Scan |
| Transformer (encoder) | BERT (`bert_tiny_en_uncased`) that picks the label type | Scan |
| LLM | Google Gemini (`gemini-3.5-flash-lite`) | Assistant |
| Traditional generative AI | VAE that makes new date label pictures | Scan (example dates) |
| Traditional generative AI | GAN that makes date pictures, compared with the VAE | experiment in `models/gan/` |

## Results

**Whole scan**, on 402 package photos no model learned from (`backend/measure_scans.py`):

- Right date filled in: 69% (279 photos). A date counts as right when it is printed on the package.
- Right label type, on the photos with the right date: 96% (267 of 279).
- 19 photos print two dates: the expiry date was filled in on 15.
- About 0.3 seconds per scan on a MacBook with an M4 chip.

**CNN**, on 120 test photos: full scanner 0.85, reading the 3 best lines 0.82, reading the whole photo 0.52.

**BERT**, on 417 test lines: 0.95 right, against 0.92 for simple keyword rules. Best before: 0.84 vs 0.56. Label words in other languages: 0.50.

**Assistant**, 15 fixed questions run 3 times: 14 of 15 passed every time, and no answer said a food is safe. Gemini down, Try again and no key all show the right message.

**VAE and GAN**, 500 new pictures each, against real date crops:

| Pictures | Readable | Realism | Variety |
|---|---|---|---|
| Real test crops | 0.98 | 0.36 | 0.288 |
| Real training crops | 0.98 | 0.48 | 0.278 |
| VAE | 0.56 | 0.43 | 0.117 |
| GAN | 0.28 | 0.43 | 0.282 |

The VAE's dates are clearer: about half read as a date, the year often clear, the month and day blurry. The GAN's pictures vary more, but much of that is noise.

**Honest notes**

- BERT's test labels were made with AI help (two passes that agreed). No person checked every line.
- 21 of the CNN's 120 test photos were also used in an early design trial.
- The 402 photos were measured again while fixing a bug (Nov 27, the app picked the made-on date) and again after the autofill change (Dec 1).
- For the assistant, one rule was added after a test question failed in an earlier run. Marks come from simple word checks, and all answers were read by us.
- The VAE and the GAN were each trained once, with settings chosen before training.
- Printed dates are a guide, not proof that food is safe. PantryPilot is a list and information tool, not a food-safety system.

## Run on your computer

You need Python 3.12 and a free Google Gemini API key for the Assistant tab. More tips are in [run_guide.txt](run_guide.txt).

**Mac or Linux**

```bash
git clone https://github.com/narasimhareddyvalam/pantrypilot.git
cd pantrypilot/backend
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env      # then put your key in .env: GEMINI_API_KEY=your-key
.venv/bin/python app.py
```

**Windows**

```bat
git clone https://github.com/narasimhareddyvalam/pantrypilot.git
cd pantrypilot\backend
py -3.12 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
copy .env.example .env
.venv\Scripts\python app.py
```

- The install is one time, takes a few minutes and needs about 2 GB.
- Get a key at https://aistudio.google.com/apikey. Without it the app still runs, but the Assistant says it is unavailable.
- The app prints two addresses. Open the first on the computer, the second on a phone on the same Wi-Fi.
- Stop the app with Ctrl+C.

**See the database:**

```bash
sqlite3 -header -column backend/pantry.db "select * from items;"
```

## Train and test the models again (optional)

The trained models are already in the repo, so this is only to check our numbers.

1. Download `Products-Real.zip` (661 MB) from the [ExpDate Google Drive folder](https://drive.google.com/drive/folders/1YuxWzVj6bT6gs6XlewEGetYrdgwZt7EH) and unzip it into `models/cnn/data/`.
2. From the project folder:

```bash
backend/.venv/bin/python models/cnn/prepare_data.py          # CNN data, about 1 minute
backend/.venv/bin/python models/cnn/train_cnn.py             # CNN, under 1 minute
backend/.venv/bin/python models/cnn/read_date.py             # CNN test numbers
backend/.venv/bin/python models/bert/make_train_lines.py     # BERT practice lines
backend/.venv/bin/python models/bert/train_bert.py           # BERT, under 1 minute (macOS or Linux)
backend/.venv/bin/python backend/measure_scans.py            # whole-scan numbers on 402 photos
backend/.venv/bin/python models/llm/run_questions.py         # assistant test, needs the Gemini key
backend/.venv/bin/python models/vae/make_crops.py            # VAE date crops
backend/.venv/bin/python models/vae/measure_samples.py models/vae/samples   # VAE scores
backend/.venv/bin/python models/vae/train_vae.py             # train the VAE again, about 4 minutes
backend/.venv/bin/python models/gan/train_gan.py             # train the GAN again, makes 500 samples
backend/.venv/bin/python models/vae/measure_samples.py models/gan/samples   # GAN scores
backend/.venv/bin/python models/gan/compare_samples.py       # GAN vs VAE table
```

Training again rewrites the model files in the repo. On another computer the numbers can come out a little different.

## API

| Method | Path | What it does |
|---|---|---|
| GET | `/` | the phone page |
| POST | `/scans` | read the date and label type from a photo (form field `image`) |
| GET, POST | `/pantry/items` | list or add pantry items |
| PATCH, DELETE | `/pantry/items/<id>` | change or remove one item |
| POST | `/assistant` | ask a question, with the pantry list |
| GET | `/vae/samples` | 8 new date pictures from the VAE |

A scan comes back as `{"rawText", "labelType", "date", "requiresReview"}`. Every error comes back as `{"error": "<one short sentence>", "code": "<code>"}`.

## Project folders

| Folder | What is in it |
|---|---|
| `backend/` | the Flask app, the phone page, the date rules, the pantry database code |
| `models/cnn/` | CNN: data prep, training, the trained model |
| `models/bert/` | BERT: training lines, training, the trained model |
| `models/llm/` | the assistant test and its saved answers |
| `models/vae/` | VAE: date crops, scores, training, the decoder and 500 samples |
| `models/gan/` | GAN: training, 500 samples, loss plot, GAN vs VAE comparison |
| `shared/fixtures/` | example scan results |
| `run_guide.txt` | step-by-step run instructions |
| `docs/` | final slides, roadmap and technical design |

## Team

| Person | Parts |
|---|---|
| Narasimha Reddy Valam | phone app (Home, Scan, Pantry, Assistant screens), scanner (OCR, CNN, BERT, date rules), scan API and pantry database, testing, code reviews, release, README, run guide, slides |
| Sreeja Pulaparty | assistant with Gemini and its test, date crops and scores, VAE and VAE examples in the app, UI polish, phone testing, slides |
| Yuhao Liu | GAN, new date pictures from it, GAN vs VAE comparison |

## Credits

- ExpDate dataset (CC BY 4.0), Korea Institute of Science and Technology (KIST). Seker, A. C., & Ahn, S. C. (2022). A generalized framework for recognition of expiration dates on product packages using fully convolutional networks. *Expert Systems with Applications*, 203, 117310. https://doi.org/10.1016/j.eswa.2022.117310
- [RapidOCR](https://github.com/RapidAI/RapidOCR) (Apache-2.0), running PaddleOCR's PP-OCRv6 models.
- BERT (Devlin et al., 2019), `bert_tiny_en_uncased` weights (Turc et al., 2019), through [KerasHub](https://github.com/keras-team/keras-hub) (Apache-2.0).
- Google Gemini API, used under the Gemini API Terms of Service.
- VAE: Kingma, D. P., & Welling, M. (2014). Auto-Encoding Variational Bayes. The layer layout follows the [Keras VAE example](https://keras.io/examples/generative/vae/) (Apache-2.0).
- GAN: Goodfellow, I., et al. (2014). Generative Adversarial Networks.
- Fonts in `backend/static/fonts`: Atkinson Hyperlegible Next and Doto (SIL Open Font License).

## License

No open-source license has been picked. The repo is public, but that does not give permission to reuse, change or share its contents.
