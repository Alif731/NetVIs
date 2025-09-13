from fastapi import FastAPI

app = FastAPI()

print("--- Simple Test Server is starting up. ---")
print("--- If you see this, the Python script itself is running. ---")

@app.get("/")
def read_root():
    print("--- SUCCESS: A client connected and the read_root() function was called! ---")
    return {"message": "Hello, it works!"}
