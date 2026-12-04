import os
import json
import matplotlib.pyplot as plt


GAN_DIR	= os.path.dirname(os.path.abspath(__file__))
HISTORY_FILE	= os.path.join(GAN_DIR, "training_history.json")
LOSS_FILE = os.path.join(GAN_DIR, "loss_plot.png")

with open(HISTORY_FILE, "r", encoding="utf-8") as f:
    history = json.load(f)

d_loss = history["d_loss"]
g_loss = history["g_loss"]

epochs = range(1, len(d_loss) + 1)

plt.figure(figsize=(10, 6))
plt.plot(epochs, d_loss, label="Discriminator Loss")
plt.plot(epochs, g_loss, label="Generator Loss")
plt.xlabel("Epoch")
plt.ylabel("Loss")
plt.title("GAN Training Loss")
plt.legend()
plt.grid(alpha=0.3)
plt.tight_layout()
plt.savefig(LOSS_FILE, dpi=300)
plt.show()