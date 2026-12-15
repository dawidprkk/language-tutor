# Language Tutor

An AI language tutor you can talk to. Have a spoken conversation at your level, or read a short story and guess the words you don't know.

## What works today

**Voice tutor (web and terminal)**
- Talk with the tutor in real time, at a level from A0 to C1. On the lesson page you talk about the story you just read, for up to 5 minutes. It is built on [LiveKit Agents](https://docs.livekit.io/agents/).
- Each language has its own voice and turn detection. Polish ends a turn on silence, because the LiveKit turn detector does not support Polish.
- Every session logs its reply delay: from your last word to the tutor's first sound.

**Reading lesson (web)**
- Log in with an email link, then pick your native language, target language and level.
- Read a short beginner story and mark a word you don't know.
- Guess what it means. An LLM checks the guess and explains the word.

Languages: English, German, Spanish, Brazilian Portuguese and Polish.

**Known limits**
- Longer live conversations have been tested in English only. Brazilian Portuguese had one short talk in the browser. The first three reply delays were 1.1 s, 0.9 s and 0.7 s.
- Nothing limits how many talks one student can start yet.
- Speech to text can mishear a learner, so the tutor may correct a mistake they did not make.
- There is one built-in beginner story per language.

## How it is built

| Part | Tool |
|---|---|
| Real-time voice | [LiveKit Agents](https://docs.livekit.io/agents/) |
| Voice models | Deepgram (speech to text), Gemma (LLM) and Gradium (text to speech), all through LiveKit Inference |
| Guess checking | Gemini |
| API and shared logic | Python, FastAPI |
| Web | Next.js, TypeScript, Tailwind |
| Data and login | [Supabase](https://supabase.com) (Postgres with row level security) |

```
web/    the screens
api/    FastAPI backend, thin
agent/  LiveKit voice agent, thin
core/   the business logic, shared by api/ and agent/
```

The web client's types are generated from the API's OpenAPI schema.

## Roadmap

- [x] Login, onboarding and levels
- [x] Story lesson with word guesses and explanations
- [x] Voice tutor in the terminal
- [x] Voice tutor in the web app
- [ ] Remember the words each student has met, and bring weak ones back
- [ ] Remember each student's mistakes
- [ ] Role-play scenarios (ordering coffee, job interview)
- [ ] Pronunciation scoring

## Run locally

### Talk to the tutor

You need a [LiveKit Cloud](https://cloud.livekit.io) project. No other account is needed.

```bash
cp .env.example .env      # fill in LIVEKIT_URL, LIVEKIT_API_KEY and LIVEKIT_API_SECRET
uv sync --all-packages
TUTOR_LANGUAGE=en TUTOR_LEVEL=B1 uv run python -m tutor_agent.main console
```

### Web app and API

These need a Supabase project. `.env.example` explains each setting. The API reads `.env`. The web app reads `web/.env.local`, so put the `NEXT_PUBLIC_` settings there. Run each command in its own terminal.

```bash
uv run uvicorn tutor_api.main:app --reload --env-file .env   # API on http://localhost:8000
uv run python -m tutor_agent.main dev                        # voice tutor for the lesson page (needs the LiveKit settings)
(cd web && npm ci && npm run dev)                            # http://localhost:3000
```

### Tests

```bash
uv run pytest -q                                     # Python: agent, core, api
(cd web && npm test)
```

### After an API change

```bash
uv run python -m tutor_api.export_openapi            # 1. refresh packages/shared/openapi.json
(cd web && npm run gen:api)                          # 2. regenerate packages/shared/src/api-types.ts from it
```

## How work happens here

Most of the code is written by AI agents, through my other project, [agent-pipeline](https://github.com/dawidprkk/agent-pipeline).

1. I write the product spec. A roadmap agent proposes the next issues, and I approve the plan.
2. A builder agent takes an issue and opens a PR with code and tests.
3. CI runs, and a reviewer agent checks the PR. A fixer agent handles the findings.
4. A script with fixed rules merges the PR when every check passes. Risky changes wait for me.

Some parts I build outside the pipeline, such as the first version of the voice agent.

## License

Copyright (C) 2026 dawidprkk

[GNU AGPL-3.0-or-later](LICENSE). You may use, study, change and share this code. If you change it and let others use your version over a network (for example, as a website or app), you must offer those users the source code of your version, under the same license.

All commits before the commit that added the AGPL `LICENSE` file were released under the MIT license and stay available under it.
