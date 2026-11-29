# Date crops, sample measures and the VAE

Makes the real date crops and the script that scores generated date images (ticket PP-16), and trains a VAE that makes new date images (ticket PP-17). The GAN uses the same crops and the same script, so the two can be compared fairly.

1. `make_crops.py` cuts the real date boxes out of the ExpDate photos as 128 x 32 grayscale PNGs.
2. `measure_samples.py` scores any folder of 128 x 32 grayscale PNGs: readability, realism and diversity.
3. `train_vae.py` trains a small VAE on the training crops and makes 500 new date images from random numbers.

| File | What it does |
|---|---|
| `make_crops.py` | Cuts the date boxes of the chosen photos. Saves `data/crops/train/` and `data/crops/real_evaluation/`. |
| `measure_samples.py` | Prints readability, realism and diversity for one folder of PNGs. |
| `train_vae.py` | Trains the VAE, saves 500 samples to `samples/`, the decoder to `data/vae_decoder.keras`, and `sample_grid.png` and `run_settings.json` here. |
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

The photos, the crops and the decoder stay out of Git (`data/` and `*.keras` are in `.gitignore`). The 500 VAE samples are kept in `samples/` (about 1 MB), so anyone can check the VAE row on the same pictures.

## Run

From the project folder, after installing `backend/requirements.txt`:

```bash
backend/.venv/bin/python models/vae/make_crops.py                                            # about 10 seconds
backend/.venv/bin/python models/vae/measure_samples.py models/vae/data/crops/real_evaluation  # about 15 seconds
backend/.venv/bin/python models/vae/train_vae.py                                             # about 4 minutes
backend/.venv/bin/python models/vae/measure_samples.py models/vae/samples                    # about 15 seconds
```

Windows: the same commands with `backend\.venv\Scripts\python` and `\` in the paths, for example `backend\.venv\Scripts\python models\vae\train_vae.py`.

Times are from a MacBook with an M1 chip.

## The VAE

A VAE has two halves. The encoder squeezes a 128 x 32 date picture into 32 hidden numbers, and the decoder rebuilds the picture from them. It learns from two scores:

- **Rebuild loss:** how far each rebuilt picture is from the real one, added up over its pixels.
- **KL loss:** keeps the hidden numbers close to a normal bell curve, so random numbers from that curve can be turned into new pictures.

After training, 500 sets of random numbers go through the decoder to make 500 new date pictures.

- **Encoder:** two convolution layers (32 and 64 filters, each halving the size), a dense layer of 128, then the 32 means and 32 log variances.
- **Decoder:** the same in reverse, ending in a sigmoid so pixels are 0 to 1.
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
| VAE (500 samples) | 0.56 | 0.43 | 0.117 |

- About half of the VAE's pictures read as a date, against almost all the real crops. Many samples show clear dates like `2021.08.18`, and others are blurry (see the grid).
- The VAE's pictures are less varied than the real crops (0.117 against 0.288). A VAE tends to make smooth, average-looking pictures.
- The VAE scores higher on realism than the real crops (0.43 against 0.36). The CNN gives smooth, centred date pictures a high score, so realism alone doesn't show that a picture looks real. It has to be read together with readability and diversity.

Known limits:
- Realism is only a stand-in. The CNN learned from whole text lines, like "Best Before: 21.01.22", not from tight date boxes, so even the real date crops score only 0.36. Generated samples should be compared with the real crops row, not with 1.
- Readability uses the scanner's simple date check, where two groups of digits with a separator count, so a blurry picture can still pass.
- Diversity counts every pixel, so background brightness counts as much as the digits, and random noise would score high. It should be read together with the other two.
- Every box is stretched to 128 x 32, the same as the CNN, so long dates look squeezed.
- The VAE learned from only 743 crops and ran once. Its loss was still falling slowly at epoch 100.

## Credit

- ExpDate dataset (CC BY 4.0), created at the Korea Institute of Science and Technology (KIST). Seker, A. C., & Ahn, S. C. (2022). A generalized framework for recognition of expiration dates on product packages using fully convolutional networks. *Expert Systems with Applications*, 203, 117310. https://doi.org/10.1016/j.eswa.2022.117310
- [RapidOCR](https://github.com/RapidAI/RapidOCR) (Apache-2.0), which runs PaddleOCR's PP-OCRv6 models.
- The VAE method: Kingma, D. P., & Welling, M. (2014). Auto-Encoding Variational Bayes. *ICLR 2014*. The layer layout follows the [Keras VAE example](https://keras.io/examples/generative/vae/) (Apache-2.0), written here without classes.
