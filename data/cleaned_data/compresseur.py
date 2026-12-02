
import gzip
import shutil
from pathlib import Path

data_dir = Path(__file__).resolve().parent

fichiers = ["train.csv", "test.csv", "validation.csv"]

for filename in fichiers:

    fichier_source = data_dir / filename
    fichier_compresse = data_dir / f"{filename}.gz"

    if fichier_source.exists():

        print(f"Compression de {filename}...")

        with open(fichier_source, "rb") as f_in:
            with gzip.open(fichier_compresse, "wb") as f_out:
                shutil.copyfileobj(f_in, f_out)

        print(f"Terminé : {fichier_compresse.name}")

    else:
        print(f"Fichier introuvable : {filename}")

print("Compression terminée !")

