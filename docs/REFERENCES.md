# References

## Prior art — know these well (interviewers will ask "how is this different?")
| Project | Why read it |
|---|---|
| [Diffy](https://github.com/opendiffy/diffy) | The noise trick: send each request to two copies of the old service + the new one; differences between the two old copies are noise |
| [GoReplay](https://github.com/probelabs/goreplay) | How traffic capture + replay works in Go |
| [Keploy](https://github.com/keploy/keploy) | Records API calls + DB calls into tests and mocks. Closest tool — study its limits |
| [GitHub Scientist](https://github.com/github/scientist) | "Run old and new, compare, always return old" — same idea in-process |
| [Strangler Fig pattern](https://martinfowler.com/bliki/StranglerFigApplication.html) | How real teams replace old systems step by step |

## Research on AI code translation
| Paper | Takeaway |
|---|---|
| [Lost in Translation: bugs introduced by LLMs while translating code (arXiv 2308.03109)](https://arxiv.org/abs/2308.03109) | LLM ports fail often; lists the common bug types |
| [AlphaTrans: repository-level code translation (arXiv 2410.24117)](https://arxiv.org/abs/2410.24117) | Translating whole repos, validating with tests |
| [Syzygy: C → Rust with equivalence testing (arXiv 2412.14234)](https://arxiv.org/abs/2412.14234) | Uses runtime behaviour to check translations — closest research idea |

## Target app
| Link | Use |
|---|---|
| [RealWorld (Conduit) spec](https://github.com/realworld-apps/realworld) | API spec + Postman collection = ready traffic |
| [Express target: node-express-realworld-example-app](https://github.com/gothinkster/node-express-realworld-example-app) | The old service. TypeScript + Express + Prisma + Postgres, MIT (package.json), 3.8k stars, has Dockerfile |
| [RealWorld implementations list](https://codebase.show/projects/realworld) | Pick the Express backend; also see existing FastAPI ports for comparison |

## Building blocks
| Link | For |
|---|---|
| [Go `httputil.ReverseProxy`](https://pkg.go.dev/net/http/httputil#ReverseProxy) | Recorder |
| [Postgres template databases](https://www.postgresql.org/docs/current/manage-ag-templatedbs.html) | Fast DB reset per session |
| [Anthropic tool use docs](https://docs.anthropic.com/en/docs/build-with-claude/tool-use) | Agent loop |
| [Langfuse docs](https://langfuse.com/docs) | Tracing agent cost + steps |
| [RQ (Redis Queue)](https://python-rq.org/) | Background jobs |
| [Testcontainers](https://testcontainers.com/) | Integration tests with real Postgres |
| [Newman](https://github.com/postmanlabs/newman) | Run the Postman collection from CLI |

## Books / reading
- *Designing Data-Intensive Applications* — ch. 5–7 help with ordering and state thinking
- [Tour of Go](https://go.dev/tour/) — before week 2
