# this is a test file
from datasets import load_dataset
import pandas as pd

# Load the Lichess openings dataset
ds = load_dataset("Lichess/chess-openings", split="train")
df = pd.DataFrame(ds)


def get_variations(opening_name):
    # Filter for a specific opening family
    return df[df['name'].str.contains(opening_name, case=False)]


print(get_variations("Sicilian Defense"))