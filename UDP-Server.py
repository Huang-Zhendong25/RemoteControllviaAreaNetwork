import os
import sys
import socket
import time
from fastapi import FastAPI, Form, Request
from fastapi.templating import Jinja2Templates

root_path = os.getcwd()
sys.path.append(root_path)

app = FastAPI()
templates = Jinja2Templates(directory="templates")

# 网络配置常量
DST_IP = "192.168.0.255"
DST_PORT = 6454
SOURCE_IP = "192.168.0.100"
SOURCE_PORT = 8888

# 设备参数常量定义
NONE_AREA = 0x00
CENTRE_AREA = 0x01
ANNULAR_AREA = 0x02
EDGE_AREA = 0x04
ALL_AREA = 0x07

NONE_CHANNEL = 0x00
R_CHANNEL = 0x01
G_CHANNEL = 0x02
B_CHANNEL = 0x04
W_CHANNEL = 0x08
A_CHANNEL = 0x10
C_CHANNEL = 0x20
ALL_CHANNEL = 0xFF

ON_STATE = 0x01
OFF_STATE = 0x00

# 系统工作模式
DEBUG_MODE = 0x00
RELIGHTING_MODE = 0x10

# 命令字
SYSTEM_MODE_CMD = 0x0255
DEBUG_MODE_CMD = 0x1000
RELIGHTING_CMD = 0x0200

# 全局Socket
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)

try:
    sock.bind((SOURCE_IP, SOURCE_PORT))
except OSError:
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind((SOURCE_IP, SOURCE_PORT))

# 校验和计算函数
def checksum(data):
    return sum(data) & 0xFF

# 构建数据包函数
def build_packet(cmd, data_bytes):
    packet = bytearray()
    packet += b'\x4C\x55'
    length = len(data_bytes) + 2
    packet += length.to_bytes(2, 'little')
    packet += cmd.to_bytes(2, 'big')
    packet += data_bytes
    cs = checksum(packet[4:])
    packet.append(cs)
    return packet

# 装调模式发送函数
def send_light_command(
    light_id: int = 1,
    region: int = ALL_AREA,
    channel: int = W_CHANNEL,
    brightness: int = 0x0a,
    state: int = ON_STATE
):
    try:
        # 切换调试模式
        pkt_mode = build_packet(SYSTEM_MODE_CMD, b'\x00')
        sock.sendto(pkt_mode, (DST_IP, DST_PORT))
        time.sleep(0.1)
        
        # 构建点灯数据包
        data = bytearray()
        data += light_id.to_bytes(2, 'little')
        data += bytes([region])
        data += bytes([channel])
        data += brightness.to_bytes(2, 'little')
        data += bytes([state])
        
        pkt_light = build_packet(DEBUG_MODE_CMD, data)
        sock.sendto(pkt_light, (DST_IP, DST_PORT))
        time.sleep(0.05)
        
        return True, "装调模式指令发送成功"
    except Exception as e:
        return False, f"装调模式发送失败：{str(e)}"

# 重光照测试模式发送函数
def send_photometry_command(
    light_id: int = 1,
    color_x: int = 0,
    color_y: int = 0,
    brightness: int = 0x0a,
    state: int = ON_STATE
):
    try:
        # 切换调试模式
        pkt_mode = build_packet(SYSTEM_MODE_CMD, b'\x10')
        sock.sendto(pkt_mode, (DST_IP, DST_PORT))
        time.sleep(0.1)
        
        # 构建重光照测试数据包
        data = bytearray()
        data += light_id.to_bytes(2, 'little')
        data += color_x.to_bytes(2, 'little')
        data += color_y.to_bytes(2, 'little')
        data += brightness.to_bytes(2, 'little')
        data += bytes([state])
        
        pkt_photometry = build_packet(RELIGHTING_CMD, data)
        sock.sendto(pkt_photometry, (DST_IP, DST_PORT))
        time.sleep(0.05)
        
        return True, "重光照测试模式指令发送成功"
    except Exception as e:
        return False, f"重光照测试模式发送失败：{str(e)}"

# 主页路由（默认显示装调模式）
@app.get("/")
async def get_config_page(request: Request, mode: str = "calibration"):
    return templates.TemplateResponse(
        "config.html",
        {
            "request": request,
            "current_mode": mode,
            "default_light_id": 1,
            "default_region": 0,
            "default_channel": 0, 
            "default_brightness": 0x0a,
            "default_state": 0,
            "default_color_x": 0,
            "default_color_y": 0
        }
    )

# 装调模式指令提交接口
@app.post("/send_calibration")
async def handle_calibration_command(
    request: Request,
    light_id: int = Form(1),
    region: int = Form(0),
    channel: int = Form(0), 
    brightness: int = Form(0x0a),
    state: int = Form(0) 
):
    success, message = send_light_command(light_id, region, channel, brightness, state)
    
    return templates.TemplateResponse(
        "config.html",
        {
            "request": request,
            "current_mode": "calibration",
            "default_light_id": light_id,
            "default_region": region,
            "default_channel": channel,
            "default_brightness": brightness,
            "default_state": state,
            "default_color_x": 0,
            "default_color_y": 0,
            "message": message,
            "success": success
        }
    )

# 重光照测试模式指令提交接口
@app.post("/send_photometry")
async def handle_photometry_command(
    request: Request,
    light_id: int = Form(1),
    color_x: int = Form(0),
    color_y: int = Form(0),
    brightness: int = Form(0x0a),
    state: int = Form(0) 
):
    success, message = send_photometry_command(light_id, color_x, color_y, brightness, state)
    
    return templates.TemplateResponse(
        "config.html",
        {
            "request": request,
            "current_mode": "photometry",
            "default_light_id": light_id,
            "default_region": 0, 
            "default_channel": 0, 
            "default_brightness": brightness,
            "default_state": state,
            "default_color_x": color_x,
            "default_color_y": color_y,
            "message": message,
            "success": success
        }
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)