import sys
import os
sys.path.insert(0, os.getcwd())

import asyncio
from backend.providers.gemini_provider import GeminiProvider

async def main():
    try:
        provider = GeminiProvider()
        res = await provider.generate(question="Who is prime minister of india?")
        print("GEMINI PROVIDER SUCCESS!")
        print("Final Answer:", res.final_answer)
        print("Hops Count:", len(res.reasoning_hops))
        for h in res.reasoning_hops:
            print(" -", h.statement)
    except Exception as exc:
        print("GEMINI ERROR:", exc)

if __name__ == "__main__":
    asyncio.run(main())
