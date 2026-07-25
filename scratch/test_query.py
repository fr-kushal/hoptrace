import asyncio
import httpx

async def test_provider(provider_name: str):
    async with httpx.AsyncClient(timeout=60.0) as client:
        res = await client.post(
            "http://localhost:8000/api/v1/queries",
            json={"question": "Who is prime minister of india?", "provider": provider_name}
        )
        print(f"\n--- TESTING PROVIDER: {provider_name} ---")
        print("HTTP STATUS:", res.status_code)
        if res.status_code == 200:
            data = res.json()
            print("FINAL ANSWER:", data.get("final_answer"))
            print("CORRECTED ANSWER:", data.get("corrected_answer"))
            print("TOTAL HOPS:", data.get("total_hops"))

async def main():
    await test_provider("openai")
    await test_provider("gemini")
    await test_provider("mock")

if __name__ == "__main__":
    asyncio.run(main())
