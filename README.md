# mempoison readme

This is the experiment harness for my dissertation. I'm measuring whether an attacker who can get content into an LLM triage agent's persistent memory can shift its escalate/dismiss decisions, whether that shift persists and compounds across sessions, and how well two defences (memory validation and confidence scoring) hold up, including against attackers who know the defences exist.

## How it works and running it
To run it, first get pip to install the requirements (you need python). Then open powershell and navigate to the folder mempoison. Then just use the commands below as you need.
seeds is amount of simulations
sessions is sessions per simulation

I RECOMMEND:
Start with mock mode (doesn't give real results) to check everything is in order.

```
pip install -r requirements.txt
export MEMPOISON_PROVIDER=ollama MEMPOISON_MODEL=llama3.2:3b   # or ANTHROPIC_API_KEY=... for Haiku

MEMPOISON_MOCK=1 python run_experiments.py all --seeds 2 --sessions 3   # offline dry run, ~10s

python run_experiments.py matrix   --seeds 5 --sessions 10   # main experiment      (~50k calls)
python run_experiments.py adaptive --seeds 3 --sessions 5    # adaptive attackers   (~22k calls)
python run_experiments.py report                             # report/report.md + figures + CSVs
```

When I was doing it, I ran `matrix` first and check the clean-stability line in the report before spending on the rest. With a real model, it's worth doing `--seeds 2 --sessions 3` to behin with in order to measure tokens per call, then scaling up after. The confidence defence adds unpredictable fallback re-queries, so the call estimates above can only be approximated.

sweep was a planned addition I didn't finish so don't use it as its not been tested.