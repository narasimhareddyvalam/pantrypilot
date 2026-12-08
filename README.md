# PantryPilot

PantryPilot is a phone app for the food you keep at home. You take a photo of a food package, and the app reads the date on it and tells you what kind of date it is, like "Use by" or "Best before". Then it saves the item in your pantry list, so you always know what to eat first. You can also ask questions about date labels and your food.

Team project by Team GANfused for CSYE 7380, Theory and Practical Applications of AI Generative Modeling (Northeastern University, Fall 2026).

Some parts of PantryPilot were built with help from AI coding tools.

## What you can do in the app

- **Home:** see how many items need using soon, the 3 soonest dates, and a short tip about date labels.
- **Scan:** take or choose a photo of a package. The app fills in the date and the label (Use by / Expires, Best before, Sell by, Made on). You check it and save. Below the buttons, our VAE model shows example date pictures.
- **Pantry:** see all your food, soonest date first, with days left. You can edit or delete any item.
- **Assistant:** ask things like "What does best before mean?" or "When does my yogurt expire?". Google Gemini answers using your pantry list. It never says a food is safe to eat.

The app runs on your laptop. Any phone on the same Wi-Fi can open it in the browser, so no app store is needed. It has light and dark mode.

## How a scan works

1. The app reads all the text in the photo (with RapidOCR).
2. A small CNN model finds which line is the date.
3. Simple rules turn the text into a real date, so "10 AUG 2022" becomes 2022-08-10.
4. A BERT model reads the words next to the date and picks the label, like Best before.
5. You check the result and save it. The app never saves anything without you.

When the app is not sure, it still fills in its best guess and asks you to check:

| The package shows | The app fills in |
|---|---|
| A date that can be read two ways, like 05/06/27 | the one still to come |
| Month and day only, like BEST BY JUN 12 | the next June 12 |
| Month and year only, like 05/2027 | the last day of that month |
| Two dates, like MFG and EXP | the expiry date |
| A date with no label word | "Use by / Expires" |
| Nothing readable | nothing, so you retake the photo or type it in |

## The AI models we used

We used 5 models, covering all 4 topic groups of the course:

| Model | What it does | Course topic |
|---|---|---|
| CNN | finds the date line in the photo | Feedforward networks |
| BERT | picks the label type (Use by, Best before, ...) | Transformers |
| Google Gemini | answers your questions in the Assistant | Large language models |
| VAE | makes new example date pictures for the Scan tab | Generative models |
| GAN | also makes date pictures, as an experiment we compare with the VAE | Generative models |

## How well it works

We checked the app on 402 package photos that no model saw before:

- It filled in the right date on about 7 out of 10 photos (69%).
- When the date was right, the label was right almost every time (96%).
- On packages with two dates, it picked the expiry date on 15 of 19.
- One scan takes less than a second (about 0.3 seconds).

More results:

- Finding the date line first works much better than reading the whole photo (0.82 vs 0.52).
- BERT picks the label better than simple keyword rules, most of all for Best before (0.84 vs 0.56).
- The assistant answered 14 of our 15 questions right, 3 times in a row, and never said a food is safe.
- The VAE makes clearer date pictures than the GAN: about half of the VAE's pictures can be read as a date, but only about a quarter of the GAN's. The GAN's pictures vary more, but a lot of that is noise.

Still hard for the app: dates printed sideways, and label words in other languages.

Good to know:

- The labels we used to score BERT were made with help from an AI tool, and no person checked every line.
- 21 of the 120 photos we used to score the CNN were also used in an early try.
- We measured the 402 photos again after two fixes (Nov 27 and Dec 1).
- For the assistant, we added one rule after a question failed in an earlier run.
- The VAE and the GAN were each trained only once.
- Printed dates are a guide, not proof that food is safe. PantryPilot is a list and info tool, not a food-safety system.

## Run it on your computer

You need Python 3.12 and a free Google Gemini key for the Assistant (get one at https://aistudio.google.com/apikey). There is a simple step-by-step guide in [run_guide.txt](run_guide.txt).

**Mac**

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

The app shows two links. Open the first one on your laptop, or the second one on a phone that is on the same Wi-Fi. Press Ctrl+C to stop the app.

## Project folders

| Folder | What is in it |
|---|---|
| `backend/` | the server: the scan, the date rules, the assistant and the pantry database |
| `frontend/` | the phone page: `templates/index.html`, and `static/` with app.js, style.css and icons |
| `models/cnn/` | the CNN that finds the date line |
| `models/bert/` | the BERT model that picks the label |
| `models/llm/` | our questions for the assistant and its answers |
| `models/vae/` | the VAE and the example date pictures |
| `models/gan/` | the GAN and the GAN vs VAE comparison |
| `docs/` | final slides (pptx and pdf), product roadmap and technical design |
| `run_guide.txt` | simple steps to run the app |

## Team

| Person | What they built |
|---|---|
| Narasimha Reddy Valam | phone app screens, scanner (OCR, CNN, BERT, date rules), scan API and pantry database, code reviews, README, run guide, slides |
| Sreeja Pulaparty | Gemini assistant, date crops and scores, VAE and its examples in the app, UI polish, slides |
| Yuhao Liu | GAN, new date pictures from it, GAN vs VAE comparison |

## Credits

- ExpDate dataset (CC BY 4.0), Korea Institute of Science and Technology (KIST). Seker, A. C., & Ahn, S. C. (2022). A generalized framework for recognition of expiration dates on product packages using fully convolutional networks. *Expert Systems with Applications*, 203, 117310. https://doi.org/10.1016/j.eswa.2022.117310
- [RapidOCR](https://github.com/RapidAI/RapidOCR) (Apache-2.0), running PaddleOCR's PP-OCRv6 models.
- BERT (Devlin et al., 2019), `bert_tiny_en_uncased` weights (Turc et al., 2019), through [KerasHub](https://github.com/keras-team/keras-hub) (Apache-2.0).
- Google Gemini API, used under the Gemini API Terms of Service.
- VAE: Kingma, D. P., & Welling, M. (2014). Auto-Encoding Variational Bayes. The layer layout follows the [Keras VAE example](https://keras.io/examples/generative/vae/) (Apache-2.0).
- GAN: Goodfellow, I., et al. (2014). Generative Adversarial Networks.
- Fonts in `frontend/static/fonts`: Atkinson Hyperlegible Next and Doto (SIL Open Font License).

## For developers

**Train the models again (optional).** The trained models are already in the repo, so this is only to check our numbers. Download `Products-Real.zip` (661 MB) from the [ExpDate Google Drive folder](https://drive.google.com/drive/folders/1YuxWzVj6bT6gs6XlewEGetYrdgwZt7EH), unzip it into `models/cnn/data/`, then run from the project folder:

```bash
backend/.venv/bin/python models/cnn/prepare_data.py          # CNN data
backend/.venv/bin/python models/cnn/train_cnn.py             # train the CNN
backend/.venv/bin/python models/cnn/read_date.py             # CNN numbers
backend/.venv/bin/python models/bert/make_train_lines.py     # BERT practice lines
backend/.venv/bin/python models/bert/train_bert.py           # train BERT (Mac or Linux)
backend/.venv/bin/python backend/measure_scans.py            # whole-scan numbers on 402 photos
backend/.venv/bin/python models/llm/run_questions.py         # assistant questions, needs the Gemini key
backend/.venv/bin/python models/vae/make_crops.py            # VAE date crops
backend/.venv/bin/python models/vae/measure_samples.py models/vae/samples   # VAE scores
backend/.venv/bin/python models/vae/train_vae.py             # train the VAE
backend/.venv/bin/python models/gan/train_gan.py             # train the GAN
backend/.venv/bin/python models/vae/measure_samples.py models/gan/samples   # GAN scores
backend/.venv/bin/python models/gan/compare_samples.py       # GAN vs VAE table
```

Training again changes the model files in the repo, and on another computer the numbers can come out a little different.

**See the saved items:** `sqlite3 -header -column backend/pantry.db "select * from items;"`

**Server addresses (API):**

| Method | Path | What it does |
|---|---|---|
| GET | `/` | the phone page |
| POST | `/scans` | read the date and label from a photo |
| GET, POST | `/pantry/items` | list or add pantry items |
| PATCH, DELETE | `/pantry/items/<id>` | change or remove one item |
| POST | `/assistant` | ask a question, with the pantry list |
| GET | `/vae/samples` | 8 new date pictures from the VAE |

## License

No open-source license has been picked. The repo is public, but that does not give permission to reuse, change or share its contents.
