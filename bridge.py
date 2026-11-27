# 펜토미노 로봇 — 블루투스 다리 (윈도우용)
# 역할: 조종 화면(app.html)을 내 컴퓨터에서 열어 주고, 화면과 핑퐁 큐브 사이에서 바이트를 그대로 전달한다.
# 패킷 내용은 만들지 않는다. 패킷은 app.html 안의 pingpong-protocol 모듈이 만든다.
# 실행: python bridge.py   /  배포: build.bat 로 PentominoRobot.exe 생성
import asyncio, json, os, re, sys, webbrowser, subprocess, socket
from aiohttp import web, WSMsgType
from bleak import BleakScanner, BleakClient

SERVICE = "6e400001-b5a3-f393-e0a9-e50e24dcca9e"
TX = "6e400002-b5a3-f393-e0a9-e50e24dcca9e"   # PC -> 큐브
RX = "6e400003-b5a3-f393-e0a9-e50e24dcca9e"   # 큐브 -> PC
NAME_RE = re.compile(r"^PINGPONG(?:\.[0-9]{2})?\.AIR$")
CHUNK = 20
SCAN_SECONDS = 120          # 노랑 버튼을 누를 때까지 기다리는 시간
PICK_WINDOW = 1.0           # 첫 큐브 발견 뒤 더 가까운 큐브가 있는지 기다리는 시간(초)
BASE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))


class Session:
    def __init__(self, ws):
        self.ws, self.client, self.scan_task = ws, None, None

    async def emit(self, **msg):
        if not self.ws.closed:
            await self.ws.send_str(json.dumps(msg, ensure_ascii=False))

    def wanted(self, name, group):
        if not name or not NAME_RE.match(name):
            return False
        return name == f"PINGPONG.{group:02d}.AIR" if group else True

    async def connect(self, group):
        await self.close_ble()
        loop = asyncio.get_running_loop()
        found, first_seen = {}, loop.create_future()

        def on_adv(device, adv):
            name = adv.local_name or device.name
            if self.wanted(name, group):
                found[device.address] = (adv.rssi if adv.rssi is not None else -999, device, name)
                if not first_seen.done():
                    first_seen.set_result(True)

        scanner = BleakScanner(detection_callback=on_adv)
        await self.emit(ev="scanning", group=group)
        await scanner.start()
        try:
            await asyncio.wait_for(first_seen, SCAN_SECONDS)
            await asyncio.sleep(PICK_WINDOW)
        except asyncio.TimeoutError:
            await self.emit(ev="error", msg="큐브를 찾지 못했습니다. 노랑 버튼을 두 번 눌렀는지 확인하세요.")
            return
        finally:
            await scanner.stop()
        rssi, device, name = max(found.values(), key=lambda t: t[0])
        await self.emit(ev="found", name=name, rssi=rssi, candidates=len(found))

        def on_disconnect(_):
            asyncio.run_coroutine_threadsafe(self.emit(ev="disconnected"), loop)

        client = BleakClient(device, disconnected_callback=on_disconnect)
        await client.connect()
        self.client = client

        def on_rx(_, data):
            asyncio.run_coroutine_threadsafe(self.emit(ev="rx", hex=bytes(data).hex()), loop)

        await client.start_notify(RX, on_rx)
        await self.emit(ev="connected", name=name)

    async def write(self, hexstr):
        if not (self.client and self.client.is_connected):
            await self.emit(ev="error", msg="큐브가 연결되어 있지 않습니다.")
            return
        data = bytes.fromhex(hexstr)
        for o in range(0, len(data), CHUNK):
            await self.client.write_gatt_char(TX, data[o:o + CHUNK], response=False)

    async def close_ble(self):
        if self.scan_task and not self.scan_task.done():
            self.scan_task.cancel()
        if self.client:
            try:
                await self.client.disconnect()
            except Exception:
                pass
            self.client = None


async def ws_handler(request):
    ws = web.WebSocketResponse(heartbeat=20)
    await ws.prepare(request)
    app = request.app
    app["clients"] += 1
    s = Session(ws)
    try:
        async for m in ws:
            if m.type != WSMsgType.TEXT:
                continue
            msg = json.loads(m.data)
            try:
                if msg["op"] == "connect":
                    s.scan_task = asyncio.create_task(s.connect(int(msg.get("group", 0))))
                    s.scan_task.add_done_callback(lambda t: t.cancelled() or (t.exception() and asyncio.create_task(s.emit(ev="error", msg=str(t.exception())))))
                elif msg["op"] == "write":
                    await s.write(msg["hex"])
                elif msg["op"] == "disconnect":
                    await s.close_ble()
                    await s.emit(ev="disconnected")
            except Exception as e:  # 화면에 그대로 알려 준다
                await s.emit(ev="error", msg=f"{type(e).__name__}: {e}")
    finally:
        await s.close_ble()
        app["clients"] -= 1
        asyncio.create_task(quit_if_idle(app))
    return ws


async def quit_if_idle(app):
    await asyncio.sleep(8)          # 새로고침은 8초 안에 다시 붙는다
    if app["clients"] == 0:
        os._exit(0)                 # 화면을 닫으면 프로그램도 끝낸다(큐브를 붙잡고 있지 않도록)


async def index(_):
    return web.FileResponse(os.path.join(BASE, "app.html"))


def free_port(preferred=8765):
    for p in [preferred] + list(range(8766, 8790)):
        with socket.socket() as so:
            try:
                so.bind(("127.0.0.1", p)); return p
            except OSError:
                continue
    raise RuntimeError("빈 포트 없음")


def open_window(url):
    for exe in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
                r"C:\Program Files\Google\Chrome\Application\chrome.exe"):
        if os.path.exists(exe):
            subprocess.Popen([exe, f"--app={url}", "--window-size=1100,760"]); return
    webbrowser.open(url)


async def main():
    app = web.Application(); app["clients"] = 0
    app.add_routes([web.get("/", index), web.get("/ws", ws_handler)])
    runner = web.AppRunner(app); await runner.setup()
    port = free_port()
    await web.TCPSite(runner, "127.0.0.1", port).start()
    url = f"http://127.0.0.1:{port}/"
    print("펜토미노 로봇 조종 화면:", url, "\n이 검은 창을 닫으면 프로그램이 끝납니다.")
    open_window(url)
    await asyncio.Event().wait()


if __name__ == "__main__":
    asyncio.run(main())
