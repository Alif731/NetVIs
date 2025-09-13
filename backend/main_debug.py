import asyncio
import queue
import socketio
import threading
import time
from fastapi import FastAPI
from scapy.all import sniff, IP, TCP, UDP

# --- Configuration ---
print("--- SCRIPT: Top-level code is running ---")
sio = socketio.AsyncServer(async_mode='asgi', cors_allowed_origins='*')
app = FastAPI()
socket_app = socketio.ASGIApp(sio, app)

packet_queue = queue.Queue()
capture_thread = None
stop_event = threading.Event()
producer_task = None

# --- Producer Thread ---
def process_packet(packet):
    # This is called frequently, so no print statement here
    if IP in packet:
        # ... (rest of the logic is the same)
        ip_layer = packet[IP]
        proto = "Other"
        src_port, dst_port = 0, 0
        if TCP in packet:
            proto = "TCP"
            src_port = packet[TCP].sport
            dst_port = packet[TCP].dport
        elif UDP in packet:
            proto = "UDP"
            src_port = packet[UDP].sport
            dst_port = packet[UDP].dport
        flow_data = {
            "protocol": proto,
            "source": f"{ip_layer.src}:{src_port}",
            "destination": f"{ip_layer.dst}:{dst_port}",
            "prediction": f"Size: {len(packet)} bytes",
            "confidence": "N/A"
        }
        packet_queue.put(flow_data)

def packet_capture_thread(stop_event_thread):
    print(f"--- THREAD ({threading.get_ident()}): Capture thread has started. ---")
    try:
        print(f"--- THREAD ({threading.get_ident()}): CALLING sniff() NOW... ---")
        # The program might freeze here if sniff() fails to initialize
        sniff(prn=process_packet, stop_filter=lambda p: stop_event_thread.is_set())
        print(f"--- THREAD ({threading.get_ident()}): sniff() has FINISHED. ---")
    except Exception as e:
        print(f"--- THREAD ({threading.get_ident()}): An error occurred in the capture thread: {e} ---")
    print(f"--- THREAD ({threading.get_ident()}): Capture thread is EXITING. ---")

# --- Consumer Task ---
async def sio_producer_task():
    print("--- ASYNC: Socket.IO producer task started. ---")
    while not stop_event.is_set():
        try:
            flow_data = packet_queue.get(timeout=0.1)
            await sio.emit('new_flow', flow_data)
        except queue.Empty:
            await asyncio.sleep(0.01)
    print("--- ASYNC: Socket.IO producer task stopped. ---")

# --- Socket.IO Event Handlers ---
@sio.on('connect')
async def connect(sid, environ):
    print(f"--- HANDLER: Client connected: {sid} ---")

@sio.on('start_capture')
async def start_capture(sid, data=None):
    global capture_thread, stop_event, producer_task
    print(f"\n--- HANDLER: Received 'start_capture' from {sid} at {time.time()} ---")

    if capture_thread is None or not capture_thread.is_alive():
        stop_event.clear()
        
        print("--- HANDLER: About to create Thread object. ---")
        capture_thread = threading.Thread(target=packet_capture_thread, args=(stop_event,), daemon=True)
        print("--- HANDLER: Thread object created. About to call thread.start(). ---")
        capture_thread.start()
        print("--- HANDLER: thread.start() returned. The new thread should be running now. ---")
        
        print("--- HANDLER: About to start background async task. ---")
        producer_task = sio.start_background_task(sio_producer_task)
        print("--- HANDLER: Background async task started. ---")
        
        print("--- HANDLER: About to emit 'status' message back to client. ---")
        await sio.emit('status', {'message': 'Capture started'}, to=sid)
        print("--- HANDLER: 'status' message emitted. Handler is now finished. ---")
    else:
        print("--- HANDLER: Capture is already running. No action taken. ---")
        await sio.emit('status', {'message': 'Capture already running'}, to=sid)

@sio.on('stop_capture')
async def stop_capture(sid, data=None):
    # ... (stop logic is likely not the issue, so it remains the same)
    global capture_thread, producer_task
    print(f"\n--- HANDLER: Received 'stop_capture' from {sid} ---")
    if capture_thread and capture_thread.is_alive():
        stop_event.set()
        capture_thread.join(timeout=2)
        if producer_task:
            try:
                await asyncio.wait_for(producer_task, timeout=2)
            except asyncio.TimeoutError:
                print("Producer task did not finish in time.")
        capture_thread = None
        producer_task = None
        while not packet_queue.empty():
            packet_queue.get_nowait()
        print("--- HANDLER: Capture stopped successfully. ---")
        await sio.emit('status', {'message': 'Capture stopped'}, to=sid)
    else:
        print("--- HANDLER: Capture not running. ---")
        await sio.emit('status', {'message': 'Capture not running'}, to=sid)


@sio.on('disconnect')
async def disconnect(sid):
    print(f"--- HANDLER: Client disconnected: {sid}. Stopping capture. ---")
    await stop_capture(sid)
