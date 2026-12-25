import os

os.environ.update(
    RAGAS_DO_NOT_TRACK="true", HF_HUB_OFFLINE="1", LANGCHAIN_TRACING_V2="false"
)
from src.rag import *
from ragas import SingleTurnSample
from ragas.metrics import NonLLMContextRecall
import asyncio


async def evaluate():
    gold = read("tests/golden/rag.json")
    db = {x["id"]: x["text"] for x in docs}
    metric = NonLLMContextRecall(threshold=0.99999)
    rows = []
    for q, id, expected in gold:
        hits = search(q)
        texts = [h["text"] for h in hits]
        recall = await metric.single_turn_ascore(
            SingleTurnSample(
                user_input=q,
                retrieved_contexts=texts or [""],
                reference_contexts=[db[id]],
            )
        )
        answer = texts[0] if texts else ""
        rows.append(
            dict(
                query=q,
                reference=id,
                key=expected,
                hits=[h["id"] for h in hits],
                answer=answer,
                recall=float(recall),
                supported=int(
                    bool(answer) and answer in texts and answer == db[hits[0]["id"]]
                ),
                relevant=int(bool(hits) and hits[0]["id"] == id and expected in answer),
            )
        )
    out = {
        k: sum(x[k] for x in rows) / len(rows)
        for k in ["recall", "supported", "relevant"]
    }
    print(out)
    write(
        "outputs/rag.json",
        dict(
            metrics=out,
            records=rows,
            engine="Ragas NonLLMContextRecall@3 + extractive checks",
            version=cfg["kb"],
        ),
    )


if __name__ == "__main__":
    asyncio.run(evaluate())
