# beeHand

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25481041.svg)](https://doi.org/10.5281/zenodo.25481041)

**Freehand drawing on the map in QGIS** – part of [BeeGis](https://beegis.it), a free suite of QGIS plugins for geological field mapping.

beeHand creates a layer group (points, lines, areas) for freehand drawing on the map with coloured pencils, a brush and an eraser. Width, colour (24 colours) and transparency can be set for each geometry; notes can be shown as labels; a lasso-selected area can be exported as SVG; tables allow geometry selection.

## Requirements
- QGIS 3.40 or later (tested on QGIS 3.40 and 3.44 LTR)
- Windows, macOS or Linux; a tablet PC with GPS is recommended in the field

## Installation
1. Download `beeHand-0.1.2.zip` from the [Releases](https://github.com/Beegis/beeHand/releases) page (or from [beegis.it](https://beegis.it)).
2. In QGIS: *Plugins > Manage and Install Plugins > Install from ZIP*, choose the file and press *Install Plugin*.
3. Save the QGIS project (.qgz) before using the plugin: the data are written in folders next to the project file.

More details are in [`beehand/README.md`](beehand/README.md) where available.

## The BeeGis plugins
[beeRock](https://github.com/Beegis/beeRock) · [beeDip](https://github.com/Beegis/beeDip) · [beePic](https://github.com/Beegis/beePic) · [beeBook](https://github.com/Beegis/beeBook) · [beeHand](https://github.com/Beegis/beeHand)

## How to cite
If you use beeHand in your work, please cite the software archive on Zenodo and the BeeGis article (in preparation):

> De Donatis, M. (2026). *beeHand* (version 0.1.2) [QGIS plugin]. Zenodo. https://doi.org/10.5281/zenodo.25481042

The DOI https://doi.org/10.5281/zenodo.25481041 always points to the latest version. Citation details are in [`CITATION.cff`](CITATION.cff); on GitHub use *Cite this repository*.

## Bug reports and ideas
Please open an [issue](https://github.com/Beegis/beeHand/issues) or write to info@beegis.it.

## Licence
beeHand is free software released under the GNU General Public License v3.0 or later (see [LICENSE](LICENSE)).

Conceived, developed and tested by Mauro De Donatis (Department of Pure and Applied Sciences (DiSPeA), University of Urbino Carlo Bo, Italy).
