"""A terminal chat for trying the answer engine. Type "quit" to stop."""
from pathlib import Path

from credassist.ai import AdaptionClient
from credassist.engine import Engine, Turn
from credassist.search import load_index, minilm
from credassist.settings import load_settings

settings = load_settings()
engine = Engine(AdaptionClient(settings.api_key, settings.models),
                load_index(Path(__file__).parents[1] / "content", minilm()), settings.cutoff)
history: list[Turn] = []
print("CredAssist. Demo credit union, not a real bank. Messages go to Adaption Labs.")
while True:
    try:
        message = input("\nYou: ")
    except (EOFError, KeyboardInterrupt):
        break
    if message.strip().lower() == "quit":
        break
    reply = engine.reply(history, message)
    print(f"\n{reply.text}")
    if reply.next_step:
        print(f"\nDO THIS NEXT: {reply.next_step}")
    for quote in reply.quotes:
        print(f"\nFrom \"{quote.section.guide_title}: {quote.section.heading}\"\n\"{quote.text}\"")
        for source in quote.section.sources:
            print(f"Official source: {source.name}, {source.url}")
    if reply.staff_reason:
        print(f"[would go to staff: {reply.staff_reason}]")
    history += [Turn("member", message), Turn("assistant", reply.text)]
