# Language Tutor

Speak with an AI language tutor. It corrects you as you talk, remembers your mistakes, and brings weak words back at the right time.

This project is built mostly by AI agents, using [agent-pipeline](https://github.com/dawidprkk/agent-pipeline). I write the issues and review the PRs. The agents plan, write code and tests, and review each other's work.

## Status

Early. The web app and agent are scaffolds with tests and CI. Features arrive one issue at a time.

## Planned stack

| Part | Tool |
|---|---|
| Real-time voice | [LiveKit Agents](https://docs.livekit.io/agents/) |
| Voice output | [ElevenLabs](https://elevenlabs.io) |
| Speech to text | [Deepgram](https://deepgram.com) |
| Brain | Claude (Haiku for fast replies, Sonnet for feedback) |
| Data and auth | [Supabase](https://supabase.com) |
| Web | Next.js on [Vercel](https://vercel.com) |
| Spaced repetition | FSRS |

## Roadmap

- [x] Scaffold: web + agent, tests, CI, agent pipeline
- [ ] Text chat with corrections
- [ ] Voice session (LiveKit + ElevenLabs + Deepgram)
- [ ] Mistake memory per student
- [ ] Spaced repetition for weak words
- [ ] Role-play scenarios (ordering coffee, job interview)
- [ ] Pronunciation scoring

## Run locally

```bash
cp .env.example .env      # fill in keys when a feature needs them

cd web && npm ci && npm run dev                      # http://localhost:3000
uv sync --all-packages && uv run pytest -q           # Python: agent, core, api
uv run uvicorn tutor_api.main:app --reload           # API on http://localhost:8000
```

## How work happens here

1. I open an issue with the **Agent task** template.
2. Label `agent:plan`: the planner agent posts a plan. Label `agent:build`: the builder agent opens a PR.
3. CI runs, and the reviewer agent comments.
4. I review. I can ask for changes with `@claude ...`, then I merge.

## License

[GNU AGPL-3.0-or-later](LICENSE). You may use, study and change this code. If you run a changed version as a service for others, you must publish your changes under the same license.

Code published before 2026-12-13 was released under the MIT license and stays available under it.
