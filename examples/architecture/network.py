"""Request and response on an existing asynchronous stream."""


async def prepare(writer, message):
    writer.write(message.encode() + b"\n")
    await writer.drain()


async def step(reader):
    response = await reader.readline()
    if not response:
        raise EOFError
    return response.decode().rstrip("\n")


async def finish(writer):
    writer.close()
    await writer.wait_closed()


async def run(reader, writer, message):
    try:
        await prepare(writer, message)
        return await step(reader)
    finally:
        await finish(writer)
