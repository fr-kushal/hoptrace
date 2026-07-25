import sys
import os
sys.path.insert(0, os.getcwd())

import asyncio
import traceback
from ai_engine.pipeline import ResearchPipeline, PipelineConfig

async def main():
    try:
        pipeline = ResearchPipeline(config=PipelineConfig(provider_name="mock"))
        res = await pipeline.run(question="Who is prime minister of india?")
        print("SUCCESS!")
        print("Final Answer (Original):", res.final_answer)
        print("Corrected Answer:", res.corrected_answer)
        print("Total Hops:", res.total_hops)
        print("Hallucination Count:", res.hallucination_count)
        if res.reasoning_graph:
            for idx, node in enumerate(res.reasoning_graph.nodes):
                print(f"\nHop #{idx + 1} ({node.hop_type}): {node.statement}")
        if res.correction_result:
            print("\nHOP DELTAS (CORRECTIONS):")
            for d in res.correction_result.hop_deltas:
                print(f"\n  Hop ID: {d.hop_id}")
                print(f"  Before: {d.original_statement}")
                print(f"  After:  {d.corrected_statement}")
    except Exception as exc:
        print("ERROR:", exc)
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(main())
