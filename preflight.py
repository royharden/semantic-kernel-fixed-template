"""Render one application-owned template with a validated synthetic literal."""
import asyncio
import json
import sys


async def preflight(payload):
    if not isinstance(payload, dict) or set(payload) != {"input"}:
        raise ValueError("expected exactly one key: input")
    value = payload["input"]
    if not isinstance(value, str) or not value.strip():
        raise ValueError("input must be a nonblank string")
    if len(value.encode("utf-8")) > 4096:
        raise ValueError("input exceeds 4096 UTF-8 bytes")

    # Validation precedes even the library import. Never construct source from value.
    from semantic_kernel.kernel import Kernel
    from semantic_kernel.functions.kernel_arguments import KernelArguments
    from semantic_kernel.prompt_template import KernelPromptTemplate, PromptTemplateConfig

    template = KernelPromptTemplate(prompt_template_config=PromptTemplateConfig(
        name="preflight", description="synthetic", template="Review item: {{$input}}"
    ))
    rendered = await template.render(Kernel(), KernelArguments(input=value))
    return {"rendered": rendered, "utf8_bytes": len(rendered.encode("utf-8"))}


def serialize(result):
    return json.dumps(result, ensure_ascii=False, separators=(",", ":"))


def main():
    try:
        result = asyncio.run(preflight(json.loads(sys.stdin.read())))
    except (ValueError, TypeError, UnicodeError) as exc:
        print(f"Invalid input: {exc}", file=sys.stderr)
        return 2
    print(serialize(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
