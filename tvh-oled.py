"""
This Python file uses the following encoding: utf-8

GPL-3.0 license
"""

# Standard modules
import os
import time
from datetime import datetime
import requests
from requests.auth import HTTPDigestAuth
import socket
import logging

# Additional pip modules
from luma.core.interface.serial import i2c
from luma.core.render import canvas
from luma.oled.device import sh1106
from PIL import Image, ImageFont
import psutil


# Display
I2C_PORT = 1
I2C_ADDRESS = 0x3C
OLED_WIDTH = 128
OLED_HEIGHT = 64
# Initialize device
serial = i2c(port=I2C_PORT, address=I2C_ADDRESS)
device = sh1106(serial, width=128, height=64)
device.contrast(255)

# Tvheadend server
TVH_HOST = "localhost"
TVH_PORT = "9981"
TVH_USER = "autopoweroff"
TVH_PASS = "password"

# Sleep time in seconds (Sleep this script for the specified time).
SLEEP_TIME = 5

# Definitions
KB = 1024
MB = KB * 1024
GB = MB * 1024
"""
NET_KB = 1000
NET_MB = NET_KB * 1000
NET_GB = NET_MB * 1000
"""
OLED_FONTSIZE = 16

# Display positions
OLED_LEFT = 0
OLED_RIGHT = OLED_WIDTH - 1
OLED_TOP = 0
OLED_BOTTOM = OLED_HEIGHT - 1
OLED_LINE1 = OLED_TOP + 0 * OLED_FONTSIZE  # Y position line 1
OLED_LINE2 = OLED_TOP + 1 * OLED_FONTSIZE  # Y position line 2
OLED_LINE3 = OLED_TOP + 2 * OLED_FONTSIZE  # Y position line 3
OLED_LINE4 = OLED_TOP + 3 * OLED_FONTSIZE  # Y position line 3

# Path
REAL_PATH = os.path.dirname(os.path.realpath(__file__))

# Text
FONT = ImageFont.truetype(REAL_PATH + "/font/PixelOperator.ttf", OLED_FONTSIZE)

# Icons 12x12px
ICON_UPCOMING_12 = Image.open(REAL_PATH + "/icons/upcoming_12.png")
ICON_CURRENT_12 = Image.open(REAL_PATH + "/icons/recording_12.png")
ICON_FINISHED_12 = Image.open(REAL_PATH + "/icons/finished_12.png")
ICON_FAILED_12 = Image.open(REAL_PATH + "/icons/failed_12.png")
ICON_REMOVED_12 = Image.open(REAL_PATH + "/icons/removed_12.png")

# Icons 13x13px
ICON_UPCOMING_13 = Image.open(REAL_PATH + "/icons/upcoming_13.png")
ICON_CURRENT_13 = Image.open(REAL_PATH + "/icons/recording_13.png")
ICON_FINISHED_13 = Image.open(REAL_PATH + "/icons/finished_13.png")
ICON_FAILED_13 = Image.open(REAL_PATH + "/icons/failed_13.png")
ICON_REMOVED_13 = Image.open(REAL_PATH + "/icons/removed_13.png")

# Logging
DIR_PATH = REAL_PATH
os.makedirs(DIR_PATH + "/logs", exist_ok=True)
now = datetime.now()
logging.basicConfig(
    format="%(asctime)s %(levelname)-8s %(lineno)-4d %(funcName)s(): %(message)s",
    filename=DIR_PATH + "/logs/%s.log" % (now.strftime("%Y_%m_%d")),
    datefmt="%H:%M:%S",
    level=logging.ERROR,
)
LOGGER = logging.getLogger(__name__)
LOGGER.debug("")
LOGGER.debug("Python script has started")


def tvh_running():
    """Is Tvheadend running? Return True or False"""
    args = socket.getaddrinfo(TVH_HOST, TVH_PORT, socket.AF_INET, socket.SOCK_STREAM)
    for family, socktype, proto, canonname, sockaddr in args:
        s = socket.socket(family, socktype, proto)
        try:
            s.connect(sockaddr)
        except socket.error as e:
            LOGGER.error(e)
            return False
        else:
            s.close()
            return True


def get_tvh_dvr_upcoming():
    """Get Tvheadend DVR upcoming from API"""
    try:
        PATH = "/api/dvr/entry/grid_upcoming"
        return requests.get(
            "http://" + TVH_HOST + ":" + str(TVH_PORT) + PATH,
            auth=HTTPDigestAuth(TVH_USER, TVH_PASS),
        )
    except Exception as e:
        LOGGER.error(e)
        return None


def get_tvh_dvr_recordings():
    """Get Tvheadend DVR recordings from API"""
    try:
        PATH = "/api/dvr/entry/grid"
        return requests.get(
            "http://" + TVH_HOST + ":" + str(TVH_PORT) + PATH,
            auth=HTTPDigestAuth(TVH_USER, TVH_PASS),
        )
    except Exception as e:
        LOGGER.error(e)
        return None


def create_json(response):
    """Create a Json object"""
    try:
        return response.json()
    except Exception as e:
        LOGGER.error(e)
        return None


def draw_disk_usage(draw, text_y, rect_x0, rect_y0, rect_x1, rect_y1):
    """Draw disk usage"""
    # Get data
    DISK_USAGE_PERCENT = psutil.disk_usage("/").percent
    # Rectangle outline
    draw.rectangle([(rect_x0, rect_y0), (rect_x1, rect_y1)], None, True, 1)
    # Rectangle bar
    BAR_WIDTH = (OLED_WIDTH - 2) / 100 * DISK_USAGE_PERCENT
    draw.rectangle(
        [
            (rect_x0 + 1, rect_y0 + 1),
            (rect_x0 + 1 + BAR_WIDTH, rect_y1 - 1),
        ],
        fill=255,
    )
    # Text
    TEXT_BUFFER = str(DISK_USAGE_PERCENT) + "%"
    TEXT_LENGTH = draw.textlength(TEXT_BUFFER, font=FONT)
    if DISK_USAGE_PERCENT <= 50:  # <= 50%
        draw.text(
            ((rect_x0 + 1 + BAR_WIDTH + OLED_WIDTH - 1) / 2 - TEXT_LENGTH / 2, text_y),
            TEXT_BUFFER,
            font=FONT,
            fill=255,
        )
    elif DISK_USAGE_PERCENT >= 50:  # >= 50%
        draw.text(
            ((rect_x0 + 1 + BAR_WIDTH) / 2 - TEXT_LENGTH / 2, text_y),
            TEXT_BUFFER,
            font=FONT,
            fill=0,
        )


def draw_tvh_dvr_recordings(draw):
    # Is Tvheadend is running?
    if not tvh_running():
        LOGGER.error("Tvheadend is DOWN. Abort script.")
        return
    else:
        LOGGER.debug("Tvheadend is UP. Proceed script.")
    # Get Tvheadend DVR recordings
    RESPONSE = get_tvh_dvr_recordings()
    if RESPONSE.status_code != 200 or RESPONSE == None:
        LOGGER.error(
            "Tvheadend response is " + str(RESPONSE.status_code) + ". Abort script."
        )
        return
    else:
        LOGGER.debug(
            "Tvheadend response is " + str(RESPONSE.status_code) + ". Proceed script."
        )
    # Create Json object
    JSON = create_json(RESPONSE)
    if JSON == None or JSON == "":
        LOGGER.error("Not a Json object. Abort script.")
        return
    else:
        LOGGER.debug("Json object created. Proceed script.")
    # Calculate values
    upcoming_count = 0
    current_count = 0
    finished_count = 0
    failed_count = 0
    removed_count = 0
    for rec in JSON["entries"]:
        if rec["sched_status"] == "scheduled":
            upcoming_count += 1
        elif rec["sched_status"] == "recording":
            current_count += 1
        elif rec["sched_status"] == "completed":
            finished_count += 1
        elif rec["sched_status"] == "completedError":
            failed_count += 1
        elif rec["sched_status"] == "removed":
            removed_count += 1

    # Icon
    ICON_SIZE = 12
    ICON_GAP = 4

    # Line 1
    # Text
    UPCOMING_TEXT_BUFFER = str(upcoming_count)
    CURRENT_TEXT_BUFFER = str(current_count)
    FINISHED_TEXT_BUFFER = str(finished_count)
    FAILED_TEXT_BUFFER = str(failed_count)
    REMOVED_TEXT_BUFFER = str(removed_count)
    # Text width
    UPCOMING_TEXT_WIDTH = draw.textlength(UPCOMING_TEXT_BUFFER, font=FONT)
    CURRENT_TEXT_WIDTH = draw.textlength(CURRENT_TEXT_BUFFER, font=FONT)
    FINISHED_TEXT_WIDTH = draw.textlength(FINISHED_TEXT_BUFFER, font=FONT)
    FAILED_TEXT_WIDTH = draw.textlength(FAILED_TEXT_BUFFER, font=FONT)
    REMOVED_TEXT_WIDTH = draw.textlength(REMOVED_TEXT_BUFFER, font=FONT)
    # All width
    UPCOMING_WIDTH = ICON_SIZE + ICON_GAP + UPCOMING_TEXT_WIDTH
    CURRENT_WIDTH = ICON_SIZE + ICON_GAP + CURRENT_TEXT_WIDTH
    FINISHED_WIDTH = ICON_SIZE + ICON_GAP + FINISHED_TEXT_WIDTH
    FAILED_WIDTH = ICON_SIZE + ICON_GAP + FAILED_TEXT_WIDTH
    REMOVED_WIDTH = ICON_SIZE + ICON_GAP + REMOVED_TEXT_WIDTH

    # Upcoming
    draw.bitmap(
        (OLED_LEFT, OLED_LINE1 + (OLED_FONTSIZE - ICON_SIZE) / 2),
        ICON_UPCOMING_12,
        fill=255,
    )
    draw.text(
        (ICON_SIZE + ICON_GAP, OLED_LINE1),
        UPCOMING_TEXT_BUFFER,
        font=FONT,
        fill=255,
    )

    # Current
    UPCOMING_X = (UPCOMING_WIDTH + OLED_RIGHT - CURRENT_WIDTH) / 2 - CURRENT_WIDTH / 2
    draw.bitmap(
        (UPCOMING_X, OLED_LINE1 + (OLED_FONTSIZE - ICON_SIZE) / 2),
        ICON_CURRENT_12,
        fill=255,
    )
    draw.text(
        (UPCOMING_X + ICON_SIZE + ICON_GAP, OLED_LINE1),
        CURRENT_TEXT_BUFFER,
        font=FONT,
        fill=255,
    )

    # Finished
    draw.bitmap(
        (OLED_RIGHT - FINISHED_WIDTH, OLED_LINE1 + (OLED_FONTSIZE - ICON_SIZE) / 2),
        ICON_FINISHED_12,
        fill=255,
    )
    draw.text(
        (OLED_RIGHT - FINISHED_TEXT_WIDTH, OLED_LINE1),
        FINISHED_TEXT_BUFFER,
        font=FONT,
        fill=255,
    )

    # Failed
    draw.bitmap(
        (OLED_LEFT, OLED_LINE2 + (OLED_FONTSIZE - ICON_SIZE) / 2),
        ICON_FAILED_12,
        fill=255,
    )
    draw.text(
        (ICON_SIZE + ICON_GAP, OLED_LINE2),
        FAILED_TEXT_BUFFER,
        font=FONT,
        fill=255,
    )

    # Removed
    draw.bitmap(
        (OLED_RIGHT - REMOVED_WIDTH, OLED_LINE2 + (OLED_FONTSIZE - ICON_SIZE) / 2),
        ICON_REMOVED_12,
        fill=255,
    )
    draw.text(
        (OLED_RIGHT - REMOVED_TEXT_WIDTH, OLED_LINE2),
        REMOVED_TEXT_BUFFER,
        font=FONT,
        fill=255,
    )


def main():
    """Main programm"""
    with canvas(device) as DRAW:
        draw_disk_usage(
            DRAW,
            OLED_LINE4,
            OLED_LEFT,
            OLED_LINE4 + 1,
            OLED_RIGHT,
            OLED_LINE4 + OLED_FONTSIZE - 1,
        )
        draw_tvh_dvr_recordings(DRAW)


if __name__ == "__main__":
    while True:
        try:
            main()
            time.sleep(SLEEP_TIME)
        except Exception as e:
            LOGGER.error(e)
