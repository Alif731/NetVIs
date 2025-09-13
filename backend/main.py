import asyncio
import queue
import socketio
import threading
import time
import socket
import dpkt
import pcap  # comes from pcap-ct
from fastapi import FastAPI

# --- Configuration ---
print("--- SCRIPT: Top-level code is running ---")
sio = socketio.AsyncServer(async_mode='asgi', cors_allowed_origins='*')
app = FastAPI()
socket_app = socketio.ASGIApp(sio, app)

packet_queue = queue.Queue()
capture_thread = None
stop_event = threading.Event()
producer_task = None

# --- Producer Thread (packet capture) ---
def packet_capture_thread(stop_event_thread, iface=None):
    print(f"--- THREAD ({threading.get_ident()}): Capture thread started ---")
    try:
        pc = pcap.pcap(name=iface, promisc=True, immediate=True, timeout_ms=50)
        print(f"--- THREAD: Listening on {pc.name} ---")

        for ts, raw_buf in pc:
            if stop_event_thread.is_set():
                break

            try:
                eth = dpkt.ethernet.Ethernet(raw_buf)
                if not isinstance(eth.data, dpkt.ip.IP):
                    continue
                ip = eth.data
                src_ip = socket.inet_ntoa(ip.src)
                dst_ip = socket.inet_ntoa(ip.dst)

                proto = "Other"
                src_port = dst_port = 0
                if isinstance(ip.data, dpkt.tcp.TCP):
                    proto = "TCP"
                    src_port = ip.data.sport
                    dst_port = ip.data.dport
                elif isinstance(ip.data, dpkt.udp.UDP):
                    proto = "UDP"
                    src_port = ip.data.sport
                    dst_port = ip.data.dport

                flow_data = {
                    "protocol": proto,
                    "source": f"{src_ip}:{src_port}",
                    "destination": f"{dst_ip}:{dst_port}",
                    "prediction": f"Size: {len(raw_buf)} bytes",
                    "confidence": "N/A"
                }
                packet_queue.put(flow_data)
            except Exception as e:
                print(f"--- THREAD: Packet parse error: {e} ---")

    except Exception as e:
        print(f"--- THREAD: Error initializing capture: {e} ---")

    print(f"--- THREAD ({threading.get_ident()}): Capture thread exiting ---")

# --- Consumer Task (async → WebSocket) ---
async def sio_producer_task():
    print("--- ASYNC: Socket.IO producer task started ---")
    while not stop_event.is_set():
        try:
            flow_data = packet_queue.get(timeout=0.1)
            await sio.emit('new_flow', flow_data)
        except queue.Empty:
            await asyncio.sleep(0.01)
    print("--- ASYNC: Socket.IO producer task stopped ---")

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
        
        iface = None
        if data and "interface" in data:
            iface = data["interface"]

        print("--- HANDLER: Starting capture thread ---")
        capture_thread = threading.Thread(target=packet_capture_thread, args=(stop_event, iface), daemon=True)
        capture_thread.start()
        
        print("--- HANDLER: Starting producer task ---")
        producer_task = sio.start_background_task(sio_producer_task)
        
        await sio.emit('status', {'message': 'Capture started'}, to=sid)
    else:
        print("--- HANDLER: Capture already running ---")
        await sio.emit('status', {'message': 'Capture already running'}, to=sid)

@sio.on('stop_capture')
async def stop_capture(sid, data=None):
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

        print("--- HANDLER: Capture stopped successfully ---")
        await sio.emit('status', {'message': 'Capture stopped'}, to=sid)
    else:
        print("--- HANDLER: Capture not running ---")
        await sio.emit('status', {'message': 'Capture not running'}, to=sid)

@sio.on('disconnect')
async def disconnect(sid):
    print(f"--- HANDLER: Client disconnected: {sid}. Stopping capture. ---")
    await stop_capture(sid)
