# Date crops, sample measures and the VAE

Makes the real date crops and the script that scores generated date images (ticket PP-16), and trains a VAE that makes new date images (ticket PP-17). The GAN uses the same crops and the same script, so the two can be compared fairly.

1. `make_crops.py` cuts the real date boxes out of the ExpDate photos as 128 x 32 grayscale PNGs.
2. `measure_samples.py` scores any folder of 128 x 32 grayscale PNGs: readability, realism and diversity.
3. `train_vae.py` trains a small VAE on the training crops and makes 500 new date images from random numbers.

| File | What it does |
|---|---|
| `make_crops.py` | Cuts the date boxes of the chosen photos. Saves `data/crops/train/` and `data/crops/real_evaluation/`. |
| `measure_samples.py` | Prints readability, realism and diversity for one folder of PNGs. |
| `train_vae.py` | Trains the VAE, saves 500 samples to `samples/`, and `vae_decoder.keras`, `sample_grid.png` and `run_settings.json` here. |
| `vae_decoder.keras` | The trained decoder (about 2 MB). The app uses it to make new date pictures on the Scan tab. |
| `samples/` | The 500 samples the results below were measured on (about 1 MB). |
| `sample_grid.png` | 32 of the VAE's samples, for the slides. |
| `run_settings.json` | The seed, settings, split, crop count, final losses and versions of the last run. |

## Data

The crops come from the Products-Real part of the ExpDate dataset. Download and unzip it as the Data section of [models/cnn/README.md](../cnn/README.md) says, so that `models/cnn/data/Products-Real/train/` and `models/cnn/data/Products-Real/evaluation/` exist.

**Crops.** Every box labelled as a date (`date` or `exp`) is cut out of the grayscale photo and stretched to 128 x 32 pixels, with no padding. This uses the helpers in `models/cnn/prepare_data.py` (`load_labels`, `load_photo`, `date_boxes_from_labels`, `cut_crop`), the same crop size and the same steps the scanner's CNN uses. Boxes taller than wide (sideways dates) or under 2 pixels are skipped (none were). Each crop is saved as `<photo name>_<box number>.png`.

**Split.** Photos are counted by place in the sorted names, where place 0 is `img_00001.jpg`.

| Crops | Photos | Crops made |
|---|---|---|
| Training (the VAE learns from these) | training photos `img_00001`-`img_00340` and `img_00401`-`img_00700` (640 photos) | 743 |
| Real evaluation crops (the yardstick) | all evaluation photos `test_00001`-`test_00665` (665 photos) | 733 |

Two groups of training photos are left out on purpose: `img_00341`-`img_00400`, the photos the CNN was checked on, and `img_00701`-`img_01102`, the 402 photos no model learned from (the whole-scan test in the main README).

**Sample format.** A folder of 128 x 32 grayscale PNGs. The crops, the VAE's samples and the GAN's samples all use it, so `measure_samples.py` works on any of them.

**Saving samples.** Save each sample as an 8-bit grayscale PNG, with each pixel set to its value (0 to 1) times 255 and no contrast stretching, so every model is measured the same way.
- `train_vae.py` does this with `Image.fromarray(np.round(x * 255).astype(np.uint8))`, where `x` is one 32 x 128 sample.
- With Keras, use `keras.utils.save_img(path, x * 255, scale=False)`, where `x` is 32 x 128 x 1. It cuts off decimals instead of rounding, so a pixel can differ by 1 out of 255.
- Don't use Keras's default (`scale=True`): it stretches every picture's contrast.

The photos and the crops stay out of Git (`data/` is in `.gitignore`). The 500 VAE samples are kept in `samples/` (about 1 MB), so anyone can check the VAE row on the same pictures. The decoder is kept in Git too, so the app can use it.

## Run

From the project folder, after installing `backend/requirements.txt`:

```bash
backend/.venv/bin/python models/vae/make_crops.py                                            # about 10 seconds
backend/.venv/bin/python models/vae/measure_samples.py models/vae/data/crops/real_evaluation  # about 15 seconds
backend/.venv/bin/python models/vae/measure_samples.py models/vae/data/crops/train            # about 15 seconds
backend/.venv/bin/python models/vae/measure_samples.py models/vae/samples                    # about 15 seconds
```

The last line scores the 500 samples kept in Git, so it gives the VAE row in Results. To train the VAE again (about 4 minutes):

```bash
backend/.venv/bin/python models/vae/train_vae.py
```

Training again replaces `samples/`, `vae_decoder.keras`, `sample_grid.png` and `run_settings.json`, which are in Git. On another computer the new pictures and numbers can come out slightly different. `git restore models/vae/samples models/vae/vae_decoder.keras models/vae/sample_grid.png models/vae/run_settings.json` brings back the run in Git.

Windows: the same commands with `backend\.venv\Scripts\python` and `\` in the paths, for example `backend\.venv\Scripts\python models\vae\train_vae.py`.

Times are from a MacBook with an M1 chip.

## The VAE

A VAE has two halves. The encoder squeezes a 128 x 32 date picture into 32 hidden numbers, and the decoder rebuilds the picture from them. It learns from two scores:

- **Rebuild loss:** binary cross-entropy between each real pixel and its rebuilt pixel, added up over the 4,096 pixels of the picture.
- **KL loss:** keeps the hidden numbers close to a normal bell curve, so random numbers from that curve can be turned into new pictures.

After training, 500 sets of random numbers go through the decoder to make 500 new date pictures.

- **Encoder:** two convolution layers (32 and 64 filters, each halving the size, to 16 x 64 and then 8 x 32), a dense layer of 128, then two dense layers for the 32 means and the 32 log variances.
- **Decoder:** a dense layer of 16,384 (8 x 32 x 64) reshaped to 8 x 32 x 64, two transposed convolution layers (64 and 32 filters, each doubling the size, to 16 x 64 and then 32 x 128), and a last convolution layer with one filter and a sigmoid, so pixels are 0 to 1.
- **Settings, chosen before training:** seed 0, 100 epochs, batch size 32, Adam with learning rate 0.001. Nothing was tuned on the evaluation crops.
- **Training:** rebuild loss 2783 at epoch 1, 2391 at epoch 50 and 2328 at epoch 100 (still falling slowly). KL loss 34 at the end.

![VAE samples](sample_grid.png)

## Measures

- **Readability:** the share of pictures where the scanner's text reader (`read_text` in `models/cnn/read_date.py`, reading the whole picture as one line) reads something that `looks_like_date` accepts.
- **Realism:** the average date score (0 to 1) that the scanner's CNN (`models/cnn/date_cnn.keras`, as committed) gives the pictures.
- **Diversity:** the average pixel difference between 2,000 random pairs of pictures (seed 0), from 0 (all the same) to 1.

## Results

Each row was measured once, on Nov 29, 2026.

| Samples | Readability | Realism | Diversity |
|---|---|---|---|
| Real evaluation crops (the yardstick) | 0.98 | 0.36 | 0.288 |
| Real training crops (what the VAE learned from) | 0.98 | 0.48 | 0.278 |
| VAE (500 samples) | 0.56 | 0.43 | 0.117 |

- About half of the VAE's pictures read as a date, against almost all the real crops. The year is often clear, but the month and day are mostly blurry, so the text reader often gets them wrong (see the grid).
- The VAE's pictures are less varied than the real crops (0.117 against 0.288 and 0.278). A VAE tends to make smooth, average-looking pictures.
- On realism, the VAE (0.43) is above the real evaluation crops (0.36) but below its own training crops (0.48). The CNN gives smooth, centred date pictures a high score, so realism alone doesn't show that a picture looks real. It has to be read together with readability and diversity.

What was tried:
- **One run.** The settings were chosen before training and not changed: seed 0, 100 epochs, batch size 32, Adam with learning rate 0.001, 32 hidden numbers, and the KL loss counted once. No other settings were tried, and the evaluation crops weren't used to choose anything.
- **Not tried yet.** The rebuild loss was still falling slowly at epoch 100, so more epochs might give sharper samples.

Known limits:
- Realism is only a stand-in. The CNN learned from whole text lines, like "Best Before: 21.01.22", not from tight date boxes, so even the real date crops score only 0.36 and 0.48. Generated samples should be compared with the real crops rows, not with 1.
- Readability uses the scanner's simple date check, where two groups of digits with a separator count, so a blurry picture can still pass.
- Diversity counts every pixel, so background brightness counts as much as the digits, and random noise would score high. It should be read together with the other two.
- Every box is stretched to 128 x 32, the same as the CNN, so long dates look squeezed.
- The VAE learned from only 743 crops and ran once. Its loss was still falling slowly at epoch 100.

## In the app

The Scan tab shows 8 date pictures that the VAE makes on the spot, and the "Show new examples" button makes 8 more. The app loads the decoder from `models/vae/vae_decoder.keras` the first time the page asks (`GET /vae/samples` in `backend/vae_samples.py`), and saves each picture the same way `train_vae.py` does. Without that file the app still runs, and the card stays hidden.

## For the slides

**Method:** a small VAE learned from 743 real date pictures (128 x 32, grayscale). Its encoder squeezes each picture into 32 numbers, and its decoder turns 32 numbers back into a picture. After 100 epochs, 500 sets of random numbers became 500 new date pictures.

**Picture:** `sample_grid.png` shows 32 of the new pictures.

**Results:** the table in Results above, with the real evaluation crops, the real training crops and the VAE in one table.

**In one line:** the VAE makes date-like pictures where the year is often clear but the month and day are mostly blurry, and they are less varied than real dates.

**For the main README:** `models/vae` cuts 128 x 32 date pictures from the ExpDate photos, scores generated pictures for readability, realism and diversity, and trains a VAE that makes 500 new date pictures. Readability, realism and diversity: real evaluation crops 0.98, 0.36 and 0.288; real training crops 0.98, 0.48 and 0.278; VAE 0.56, 0.43 and 0.117.

## Credit

- ExpDate dataset (CC BY 4.0), created at the Korea Institute of Science and Technology (KIST). Seker, A. C., & Ahn, S. C. (2022). A generalized framework for recognition of expiration dates on product packages using fully convolutional networks. *Expert Systems with Applications*, 203, 117310. https://doi.org/10.1016/j.eswa.2022.117310
- [RapidOCR](https://github.com/RapidAI/RapidOCR) (Apache-2.0), which runs PaddleOCR's PP-OCRv6 models.
- The VAE method: Kingma, D. P., & Welling, M. (2014). Auto-Encoding Variational Bayes. *ICLR 2014*. The layer layout follows the [Keras VAE example](https://keras.io/examples/generative/vae/) (Apache-2.0), written here without classes.
