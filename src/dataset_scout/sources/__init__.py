from ..http import Http
from .base import Source, SourceUnavailable
from .datacite import DataCite
from .figshare import Figshare
from .huggingface import HuggingFace
from .kaggle import Kaggle
from .mendeley import Mendeley
from .openneuro import OpenNeuro
from .physionet import PhysioNet
from .zenodo import Zenodo

# Sıra önemli: aynı veri seti iki yerde çıkarsa listede önce gelen kaynak tutulur.
ALL = {c.name: c for c in (PhysioNet, OpenNeuro, Mendeley, Zenodo, Figshare, HuggingFace, DataCite, Kaggle)}


def build(names: list[str], http: Http | None = None) -> list[Source]:
    unknown = [n for n in names if n not in ALL]
    if unknown:
        raise ValueError(f"Bilinmeyen kaynak: {', '.join(unknown)}. Geçerli olanlar: {', '.join(ALL)}")
    http = http or Http()
    return [ALL[n](http) for n in ALL if n in names]


__all__ = ["ALL", "Source", "SourceUnavailable", "build"]
