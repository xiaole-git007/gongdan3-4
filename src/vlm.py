from src.tools import *
from pydantic import BaseModel, ConfigDict
from typing import Literal
from base64 import b64encode


class Observation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    shape: Literal["圆形构件", "非圆形构件", "无法确认"]
    appearance: Literal[
        "局部明暗差异", "边缘轮廓不规则", "表面纹理不均", "未见明显异常", "无法确认"
    ]
    location: Literal[
        "中央", "上方", "下方", "左侧", "右侧", "外缘", "多处", "无法确认"
    ]


def interpret(cam):
    raw = cam["result"]
    cv = raw["inspection_result"]
    imgs = [verified_blob(cam[k]) for k in ["image", "heat"]]
    context = dict(
        task=raw["task_type"],
        sample=raw["sample_id"],
        product_model=None,
        boxes=cv["defects"],
        cv_status=cv["status"],
    )
    prompt = Path("prompts/vision-1.0.txt").read_text("utf8")
    payload = dict(
        model=cfg["vlm"],
        prompt=prompt + json.dumps(context, ensure_ascii=False),
        images=[b64encode(b).decode() for b in imgs],
        stream=False,
        think=False,
        options=dict(temperature=0.35, num_ctx=4096, num_predict=1600, seed=34),
        keep_alive="5m",
    )
    key = sha(json.dumps(payload, sort_keys=True).encode())
    path = Path("local/vlm") / (key + ".json")
    cached = path.exists()
    if cached:
        res = read(path)
    else:
        payload["messages"] = [
            dict(
                role="user",
                content=payload.pop("prompt")
                + " 只输出一个 JSON 对象，严格按以下字段及枚举填写。"
                + json.dumps(
                    Observation.model_json_schema()["properties"], ensure_ascii=False
                ),
                images=payload.pop("images"),
            )
        ]
        res = ask(cfg["ollama"] + "chat", payload, 150)
        res["response"] = res["message"]["content"]
        write(
            "local/last-model.json",
            {k: res[k] for k in ["response", "done_reason", "eval_count"]},
        )
        res = {k: res[k] for k in ["response", "model", "created_at"]}
    obs = Observation.model_validate_json(
        res["response"].strip().removeprefix("`json").removesuffix("`").strip()
    )
    if not cached:
        write(path, res)
    if obs.appearance in ("未见明显异常", "无法确认"):
        obs.location = "无法确认"
    uncertain = (
        obs.appearance == "无法确认"
        or obs.location == "无法确认"
        and obs.appearance != "未见明显异常"
    )
    status = (
        "无法确认"
        if uncertain
        else (
            "方向一致"
            if (cv["status"] == "OK") == (obs.appearance == "未见明显异常")
            else "需核对"
        )
    )
    return dict(
        **obs.model_dump(),
        comparison=status,
        model=res["model"],
        time=res["created_at"],
        key=key,
        prompt=cfg["prompt"],
        cached=cached,
        context=context
    )


if __name__ == "__main__":
    write("schemas/observation.json", Observation.model_json_schema())
    for uid in read("configs/cases.json").values():
        if uid.startswith("SIM"):
            print(uid, interpret(read("local/" + uid + ".json")["visual"]), flush=True)
