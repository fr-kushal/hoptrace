"""HopTrace Datasets API"""
from __future__ import annotations
from typing import Any
from fastapi import APIRouter, BackgroundTasks, HTTPException, Query
from backend.core.logging import get_logger

logger = get_logger(__name__)
router = APIRouter()

DATASET_REGISTRY = {
    "hotpotqa": {"name": "hotpotqa", "display_name": "HotpotQA", "task_type": "multi_hop_qa", "hf_name": "hotpot_qa"},
    "fever": {"name": "fever", "display_name": "FEVER", "task_type": "fact_verification", "hf_name": "fever"},
    "musique": {"name": "musique", "display_name": "MuSiQue", "task_type": "multi_hop_qa", "hf_name": "musique_qa"},
    "strategyqa": {"name": "strategyqa", "display_name": "StrategyQA", "task_type": "multi_hop_binary_qa", "hf_name": "wics/strategy-qa"},
    "2wikimultihopqa": {"name": "2wikimultihopqa", "display_name": "2WikiMultiHopQA", "task_type": "multi_hop_qa", "hf_name": "voidful/2WikiMultiHopQA"},
}


@router.get("", summary="List all datasets")
async def list_datasets() -> list[dict[str, Any]]:
    from dataset_layer.base import get_dataset_loader, get_all_dataset_names
    results = []
    for name in get_all_dataset_names():
        try:
            loader = get_dataset_loader(name)
            info = loader.info
            results.append(info.to_dict())
        except Exception as exc:
            results.append({"name": name, "error": str(exc)})
    return results


@router.post("/{dataset_name}/download", summary="Download a dataset")
async def download_dataset(
    dataset_name: str,
    background_tasks: BackgroundTasks,
) -> dict[str, str]:
    if dataset_name not in DATASET_REGISTRY:
        raise HTTPException(status_code=404, detail=f"Dataset '{dataset_name}' not found")

    async def _download() -> None:
        try:
            from dataset_layer.base import get_dataset_loader
            loader = get_dataset_loader(dataset_name)
            loader.download()
            logger.info("dataset_downloaded", dataset=dataset_name)
        except Exception as exc:
            logger.error("dataset_download_error", dataset=dataset_name, error=str(exc))

    background_tasks.add_task(_download)
    return {"message": f"Download of '{dataset_name}' started in background"}


@router.get("/{dataset_name}/samples", summary="Browse dataset samples")
async def get_samples(
    dataset_name: str,
    split: str = Query(default="validation"),
    limit: int = Query(default=20, le=200),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    try:
        from dataset_layer.base import get_dataset_loader
        loader = get_dataset_loader(dataset_name)
        all_samples = loader.load_split(split, max_samples=offset + limit)
        samples = all_samples[offset:offset + limit]
        return {
            "dataset": dataset_name,
            "split": split,
            "total": len(all_samples),
            "offset": offset,
            "limit": limit,
            "samples": [s.to_dict() for s in samples],
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/{dataset_name}/stats", summary="Get dataset statistics")
async def get_dataset_stats(
    dataset_name: str,
    split: str = Query(default="validation"),
) -> dict[str, Any]:
    try:
        from dataset_layer.base import get_dataset_loader
        loader = get_dataset_loader(dataset_name)
        samples = loader.load_split(split, max_samples=200)
        stats = loader.compute_statistics(samples)
        return {"dataset": dataset_name, "split": split, "statistics": stats}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
