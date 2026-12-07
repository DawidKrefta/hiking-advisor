import math
from threading import Lock

import faiss
import numpy as np
import pandas as pd
from sentence_transformers import SentenceTransformer

from app.config import DATA_PATH, INDEX_PATH
from app.state_names import normalize_state


RESULT_COLUMNS = [
    "slug",
    "name",
    "forest_name",
    "state_names",
    "miles",
    "grade",
    "surfaces",
    "wilderness",
    "motorized",
    "start_lat",
    "start_lon",
    "similarity_score",
]


class TrailSearch:
    def __init__(self) -> None:
        self.trails = pd.read_csv(DATA_PATH)
        self.index = faiss.read_index(str(INDEX_PATH))
        if len(self.trails) != self.index.ntotal:
            raise ValueError(
                "The trail CSV and FAISS index contain different row counts: "
                f"{len(self.trails)} != {self.index.ntotal}."
            )

        self.model = SentenceTransformer("all-MiniLM-L6-v2")
        if self.model.get_embedding_dimension() != self.index.d:
            raise ValueError(
                "The embedding model dimension does not match the FAISS index."
            )
        self.embeddings = np.asarray(
            self.index.reconstruct_n(0, self.index.ntotal), dtype="float32"
        )
        self.by_slug = self.trails.set_index("slug", drop=False)

    def search(
        self,
        query: str,
        *,
        state: str | None = None,
        min_miles: float | None = None,
        max_miles: float | None = None,
        max_grade: float | None = None,
        motorized: str | None = None,
        surface: str | None = None,
        top_k: int = 3,
    ) -> list[dict]:
        filtered = self.trails

        if state:
            requested_state = normalize_state(state)
            if requested_state is None:
                raise ValueError("state must be a valid US state name")
            filtered = filtered[
                filtered["state_names"]
                .fillna("")
                .astype(str)
                .str.split(";")
                .apply(
                    lambda states: requested_state
                    in {item.strip() for item in states}
                )
            ]
        if min_miles is not None:
            filtered = filtered[filtered["miles"] >= min_miles]
        if max_miles is not None:
            filtered = filtered[filtered["miles"] <= max_miles]
        if max_grade is not None:
            filtered = filtered[filtered["grade_upper"] <= max_grade]
        if motorized:
            filtered = filtered[filtered["motorized"] == motorized]
        if surface:
            filtered = filtered[
                filtered["surfaces"]
                .fillna("")
                .astype(str)
                .str.split(";")
                .apply(
                    lambda surfaces: surface
                    in {item.strip() for item in surfaces}
                )
            ]

        if filtered.empty:
            return []

        query_embedding = self.model.encode(
            [query], normalize_embeddings=True
        ).astype("float32")
        candidate_index = faiss.IndexFlatIP(self.index.d)
        candidate_index.add(self.embeddings[filtered.index.to_numpy()])

        scores, positions = candidate_index.search(
            query_embedding, min(top_k, len(filtered))
        )
        results = filtered.iloc[positions[0]].copy()
        results["similarity_score"] = scores[0]
        return [_clean_record(record) for record in results[RESULT_COLUMNS].to_dict("records")]

    def get_by_slug(self, slug: str) -> dict | None:
        if slug not in self.by_slug.index:
            return None
        row = self.by_slug.loc[slug]
        if isinstance(row, pd.DataFrame):
            row = row.iloc[0]
        return _clean_record(row.to_dict())

    def filter_options(self) -> dict[str, list[str]]:
        states = set()
        surfaces = set()
        for value in self.trails["state_names"].fillna(""):
            states.update(item.strip() for item in str(value).split(";") if item.strip())
        for value in self.trails["surfaces"].fillna("Unknown"):
            surfaces.update(
                item.strip() for item in str(value).split(";") if item.strip()
            )
        return {
            "state_names": sorted(states),
            "surfaces": sorted(surfaces),
            "motorized": ["N", "Y"],
        }

    def locations(self) -> list[dict]:
        columns = ["slug", "name", "state_names", "start_lat", "start_lon"]
        return [
            _clean_record(record)
            for record in self.trails[columns].to_dict("records")
        ]


def _clean_record(record: dict) -> dict:
    cleaned = {}
    for key, value in record.items():
        if pd.isna(value):
            cleaned[key] = None
        elif isinstance(value, np.generic):
            cleaned[key] = value.item()
        elif isinstance(value, float) and not math.isfinite(value):
            cleaned[key] = None
        else:
            cleaned[key] = value
    return cleaned


_search_instance: TrailSearch | None = None
_search_lock = Lock()


def get_trail_search() -> TrailSearch:
    global _search_instance
    if _search_instance is None:
        with _search_lock:
            if _search_instance is None:
                _search_instance = TrailSearch()
    return _search_instance
