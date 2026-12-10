from dataclasses import dataclass

# USD per million tokens: input, output, cache write, cache read.
PRICES = {
    "claude-opus-5-5": (4.00, 20.00, 5.00, 0.20),
    "claude-sonnet-5-5": (2.00, 10.00, 2.50, 0.10),
}


class BudgetExceeded(Exception):
    pass


@dataclass
class Budget:
    model: str
    max_usd: float
    max_steps: int
    usd: float = 0.0
    steps: int = 0

    def charge(self, usage) -> float:
        inp, out, write, read = PRICES.get(self.model, (0, 0, 0, 0))
        cost = (
            usage.input_tokens * inp
            + usage.output_tokens * out
            + (getattr(usage, "cache_creation_input_tokens", 0) or 0) * write
            + (getattr(usage, "cache_read_input_tokens", 0) or 0) * read
        ) / 1_000_000
        self.usd += cost
        self.steps += 1
        return cost

    def check(self):
        if self.usd >= self.max_usd:
            raise BudgetExceeded(f"spent ${self.usd:.2f} of ${self.max_usd:.2f}")
        if self.steps >= self.max_steps:
            raise BudgetExceeded(f"used {self.steps} of {self.max_steps} steps")
