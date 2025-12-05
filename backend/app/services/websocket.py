from typing import Dict, List
from fastapi import WebSocket
from datetime import datetime
import json


class ConnectionManager:
    def __init__(self):
        # user_id -> List[WebSocket]
        self.active_connections: Dict[int, List[WebSocket]] = {}
        # user_id -> {'type': 'private'|'group', 'id': int} - chat activo del usuario
        self.active_chats: Dict[int, Dict] = {}

    async def connect(self, websocket: WebSocket, user_id: int):
        """Conecta un usuario al WebSocket"""
        await websocket.accept()
        if user_id not in self.active_connections:
            self.active_connections[user_id] = []
        self.active_connections[user_id].append(websocket)

    def disconnect(self, websocket: WebSocket, user_id: int):
        """Desconecta un usuario del WebSocket"""
        if user_id in self.active_connections:
            if websocket in self.active_connections[user_id]:
                self.active_connections[user_id].remove(websocket)
            if not self.active_connections[user_id]:
                del self.active_connections[user_id]

    async def send_personal_message(self, message: dict, user_id: int):
        """Envía un mensaje a un usuario específico"""
        if user_id in self.active_connections:
            for connection in self.active_connections[user_id]:
                try:
                    await connection.send_json(message)
                except:
                    pass

    async def send_group_message(self, message: dict, user_ids: List[int]):
        """Envía un mensaje a múltiples usuarios (grupo)"""
        for user_id in user_ids:
            await self.send_personal_message(message, user_id)

    def is_user_online(self, user_id: int) -> bool:
        """Verifica si un usuario está online"""
        return user_id in self.active_connections and len(self.active_connections[user_id]) > 0

    def set_active_chat(self, user_id: int, chat_type: str, chat_id: int):
        """Establece el chat activo para un usuario"""
        self.active_chats[user_id] = {'type': chat_type, 'id': chat_id}

    def clear_active_chat(self, user_id: int):
        """Limpia el chat activo de un usuario"""
        if user_id in self.active_chats:
            del self.active_chats[user_id]

    def is_user_viewing_chat(self, user_id: int, chat_type: str, chat_id: int) -> bool:
        """Verifica si un usuario está viendo un chat específico"""
        if user_id not in self.active_chats:
            return False
        active = self.active_chats[user_id]
        return active.get('type') == chat_type and active.get('id') == chat_id


# Instancia global del manager
manager = ConnectionManager()
