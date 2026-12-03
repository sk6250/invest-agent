from anthropic import Anthropic

client = Anthropic()  # reads ANTHROPIC_API_KEY automatically

resp = client.messages.create(
    model="claude-haiku-5-5",
    max_tokens=200,  # cost guard
    messages=[{"role": "user",
               "content": "In 2 lines, what is a stocks and shares ISA?"}],
)

print(resp.content[0].text)
print("Tokens in/out:", resp.usage.input_tokens, resp.usage.output_tokens)