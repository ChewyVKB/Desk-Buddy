# How the papers are made

This folder is only needed for changing the design. For building a robot, see the [build guide](../docs/BUILD-GUIDE.pdf).

Every size comes from `../enclosure/3D source/model.json`. Change the 3D model first, then make the papers again.

| Folder | Makes |
|---|---|
| `prod/docs/` | README, build guide, specification, data sheet. The `.src.md` files are the texts to edit; `{{...}}` is filled in from the model |
| `prod/partslist/` | `parts-list.xlsx`, from `prod/docs/parts-final.json` |
| `prod/electronics/` | Wire list, solder boards, power budget and wiring pictures. `electronics.md` explains the choices, `software-changes.md` lists what the software must follow |
| `prod/drawings/` | The 24 blueprint sheets, one `s_*.py` for each part or view |
| `prod/kit/` | The web page of the build kit |
| `website.py` | The website: that page, the simulator and the downloads, stored on the branch `website` |
| `prod/research/` | What was found about bought parts, and open questions |
| `prod/FACTS.md` | The decisions the design started from. Where it differs from `model.json`, `model.json` wins |
| `simulator pictures/` | Turns pictures of the 3D model into the simulator's robot. The big source pictures are not kept |

Needs Python 3.13 and Google Chrome (for the PDFs):

```
python -m pip install -r requirements.txt
python build.py          # a trial in prod/stage, changes nothing else
python build.py --go     # puts the papers in place and makes the zip
python website.py --branch   # after a commit: stores the website on the branch "website"; pushing it updates the site
```

The blueprints are made on their own. The first time takes a while:

```
cd prod/drawings
python blueprints.py sheets_final.py build
python blueprints.py sheets_final.py merge ../../../docs/blueprints.pdf
```
