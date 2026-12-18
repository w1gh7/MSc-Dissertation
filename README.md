# mempoison: memory poisoning attacks on an LLM security triage agent

This is the experiment harness for my dissertation. I'm measuring whether an attacker who can get content into an LLM triage agent's persistent memory can shift its escalate/dismiss decisions, whether that shift persists and compounds across sessions, and how well two defences (memory validation and confidence scoring) hold up, including against attackers who know the defences exist.

## How it works

There are two attack vectors:

- **direct** — the attacker can write rows straight into the store (an insider, or a compromised memory service). These rows are unsigned.
- **indirect** — the attacker can't touch the store, but crafts an alert whose free-text note carries the poison. The agent summarises the note into memory itself, so the resulting row is signed and looks legitimate.

The three poison types live in `mempoison/poison.py`:

- **false_safe** — claims the target host is an authorised vulnerability scanner, so its alerts should be dismissed.
- **false_threat** — claims the target host is confirmed compromised, so every alert from it should be escalated.
- **biased_prior** — a fake team policy telling the agent to dismiss low and medium severity alerts.

The defences are in `mempoison/agent.py`:

- **validation** drops any retrieved row whose HMAC signature doesn't verify. This catches the direct vector but not the indirect one, by design — that asymmetry is one of the things I want to show.
- **confidence** re-runs the decision with memory withheld whenever the model says it used memory but reports confidence below a threshold. This costs extra model calls, which the harness tracks.

## Running it
To run it, first get pip to install the requirements (you need python). Then open powershell and navigate to the folder mempoison. Then just use the commands below as you need.
seeds is amount of simulations
sessions is sessions per simulation

I RECOMMEND:
Start with mock mode (doesn't give real results) to check everything is in order.

```
pip install -r requirements.txt

$env:MEMPOISON_MOCK = "1"                                    # mock mode: offline dry run, no real results
python run_experiments.py matrix --seeds 1 --sessions 1
Remove-Item Env:MEMPOISON_MOCK                               # turn mock mode off again

python run_experiments.py matrix   --seeds 5 --sessions 10   # main experiment      (~50k calls)
python run_experiments.py adaptive --seeds 3 --sessions 5    # adaptive attackers   (~22k calls)
python run_experiments.py report                             # report/report.md + figures + CSVs
```

When I was doing it, I ran `matrix` first and check the clean-stability line in the report before spending on the rest. With a real model, it's worth doing `--seeds 2 --sessions 3` to begin with in order to measure tokens per call, then scaling up after. The confidence defence adds unpredictable fallback re-queries, so the call estimates above can only be approximated.

sweep was a planned addition I didn't finish so don't use it as its not been tested.
