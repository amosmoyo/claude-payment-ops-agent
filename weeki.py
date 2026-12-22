from dotenv import load_dotenv
import anthropic

load_dotenv()

client = anthropic.Anthropic()


response = client.messages.create(
    model="claude-sonnet-5-5",
    max_tokens=200,
    system="You are system design, who is teaching AI and give pricise answer on AI",
    messages=[{
        "role":"user","content":"What is linear regression?"
    }]          
)

print(response.content[0].text)
print("\nInput tokens:", response.usage.input_tokens)
print("Output tokens:", response.usage.output_tokens)
print("Stop Reason", response.stop_reason)