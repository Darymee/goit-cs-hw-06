import os
import socket
import http.server
import urllib.parse
import logging
import multiprocessing
from datetime import datetime
from config import HTTP_PORT, SOCKET_PORT, MONGO_URI, STATIC_DIR
import pymongo

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)


class SimpleHTTPRequestHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        parsed_path = urllib.parse.urlparse(self.path)
        path = parsed_path.path

        routes = {
            "/": ("index.html", "text/html"),
            "/index.html": ("index.html", "text/html"),
            "/message.html": ("message.html", "text/html"),
            "/error.html": ("error.html", "text/html"),
            "/style.css": ("style.css", "text/css"),
            "/logo.png": ("logo.png", "image/png"),
        }

        if path in routes:
            filename, content_type = routes[path]
            full_path = os.path.join(STATIC_DIR, filename)

            if os.path.exists(full_path):
                try:
                    with open(full_path, "rb") as f:
                        content = f.read()
                    self.send_response(200)
                    self.send_header("Content-type", content_type)
                    self.send_header("Content-Length", str(len(content)))
                    self.end_headers()
                    self.wfile.write(content)
                except Exception as e:
                    logging.error(f"Помилка обробки {full_path}: {e}")
                    self.send_error(500, "Internal Server Error")
            else:
                self.send_error(404, "File Not Found")
        else:
            error_path = os.path.join(STATIC_DIR, "error.html")
            self.send_response(404)
            self.send_header("Content-type", "text/html")
            self.end_headers()
            try:
                with open(error_path, "rb") as f:
                    self.wfile.write(f.read())
            except:
                self.wfile.write(b"404 Not Found")

    def do_POST(self):
        parsed_path = urllib.parse.urlparse(self.path)
        if parsed_path.path == "/message":
            content_length = int(self.headers.get("Content-Length", 0))
            post_data = self.rfile.read(content_length)

            try:
                with socket.create_connection(("localhost", SOCKET_PORT)) as sock:
                    sock.sendall(post_data)

                self.send_response(200)
                self.send_header("Content-type", "text/html")
                self.end_headers()
                self.wfile.write(
                    b"<html><body><h1>Message sent successfully!</h1></body></html>"
                )

            except Exception as e:
                logging.error(f"Помилка надсилання до Socket-сервера: {e}")
                self.send_error(500, "Internal Server Error")
        else:
            self.send_error(404, "Not Found")


def run_http_server():
    server_address = ("", HTTP_PORT)
    httpd = http.server.HTTPServer(server_address, SimpleHTTPRequestHandler)
    logging.info(f"HTTP сервер запущено на порту {HTTP_PORT}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    httpd.server_close()


def run_socket_server():
    try:
        client = pymongo.MongoClient(MONGO_URI)
        db = client["messages_db"]
        collection = db["messages"]
        logging.info("Підключено до MongoDB")
    except Exception as e:
        logging.error(f"Помилка підключення до MongoDB: {e}")
        return

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server_sock:
        server_sock.bind(("", SOCKET_PORT))
        server_sock.listen(5)
        logging.info(f"Socket сервер слухає порт {SOCKET_PORT}")

        while True:
            conn, addr = server_sock.accept()
            with conn:
                try:
                    data = b""
                    while True:
                        chunk = conn.recv(1024)
                        if not chunk:
                            break
                        data += chunk

                    if data:
                        parsed = urllib.parse.parse_qs(data.decode("utf-8"))
                        message_doc = {
                            "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f"),
                            "username": parsed.get("username", [""])[0],
                            "message": parsed.get("message", [""])[0],
                        }
                        collection.insert_one(message_doc)
                        logging.info(f"Повідомлення додано до MongoDB: {message_doc}")
                except Exception as e:
                    logging.error(f"Помилка обробки даних: {e}")


if __name__ == "__main__":
    http_proc = multiprocessing.Process(target=run_http_server)
    socket_proc = multiprocessing.Process(target=run_socket_server)

    http_proc.start()
    socket_proc.start()

    http_proc.join()
    socket_proc.join()
