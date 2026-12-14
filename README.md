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
uv run python -m tutor_api.export_openapi            # 1. refresh packages/shared/openapi.json after API changes
(cd web && npm run gen:api)                          # 2. regenerate packages/shared/src/api-types.ts from it
```

## How work happens here

1. I open an issue with the **Agent task** template.
2. Label `agent:plan`: the planner agent posts a plan. Label `agent:build`: the builder agent opens a PR.
3. CI runs, and the reviewer agent comments.
4. I review. I can ask for changes with `@claude ...`, then I merge.

## License

Copyright (C) 2026 dawidprkk

[GNU AGPL-3.0-or-later](LICENSE). You may use, study, change and share this code. If you change it and let others use your version over a network (for example, as a website or app), you must offer those users the source code of your version, under the same license.

All commits before the commit that added the AGPL `LICENSE` file were released under the MIT license and stay available under it.
