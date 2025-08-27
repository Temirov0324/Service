import json
import logging
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser

User = get_user_model()
logger = logging.getLogger('apps.orders')


class OrderConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        try:
            # Get user from scope (set by auth middleware)
            self.user = self.scope["user"]
            
            if isinstance(self.user, AnonymousUser):
                await self.close()
                return
            

            self.user_group_name = f"user_{self.user.id}"
            await self.channel_layer.group_add(
                self.user_group_name,
                self.channel_name
            )
            
            # Add user to role-based groups
            await self.channel_layer.group_add(
                f"role_{self.user.role}",
                self.channel_name
            )
            
            # If worker, add to specialty and gender groups
            if self.user.role == 'worker':
                if self.user.specialty:
                    await self.channel_layer.group_add(
                        f"specialty_{self.user.specialty}",
                        self.channel_name
                    )
                
                if self.user.gender:
                    await self.channel_layer.group_add(
                        f"specialty_{self.user.specialty}_gender_{self.user.gender}",
                        self.channel_name
                    )
            
            await self.accept()
            logger.info(f"WebSocket connected: {self.user.username} ({self.user.role})")
            
        except Exception as e:
            logger.error(f"WebSocket connection error: {str(e)}")
            await self.close()
    
    async def disconnect(self, close_code):
        try:
            if hasattr(self, 'user') and not isinstance(self.user, AnonymousUser):
                # Remove from all groups
                await self.channel_layer.group_discard(
                    self.user_group_name,
                    self.channel_name
                )
                
                await self.channel_layer.group_discard(
                    f"role_{self.user.role}",
                    self.channel_name
                )
                
                if self.user.role == 'worker' and self.user.specialty:
                    await self.channel_layer.group_discard(
                        f"specialty_{self.user.specialty}",
                        self.channel_name
                    )
                    
                    if self.user.gender:
                        await self.channel_layer.group_discard(
                            f"specialty_{self.user.specialty}_gender_{self.user.gender}",
                            self.channel_name
                        )
                
                logger.info(f"WebSocket disconnected: {self.user.username}")
                
        except Exception as e:
            logger.error(f"WebSocket disconnection error: {str(e)}")
    
    async def receive(self, text_data):
        try:
            text_data_json = json.loads(text_data)
            message_type = text_data_json.get('type')
            
            if message_type == 'ping':
                await self.send(text_data=json.dumps({
                    'type': 'pong',
                    'timestamp': text_data_json.get('timestamp')
                }))
            
        except Exception as e:
            logger.error(f"WebSocket receive error: {str(e)}")
    

    async def new_order(self, event):
        await self.send(text_data=json.dumps({
            'type': 'new_order',
            'data': event['data']
        }))
    

    async def new_paid_order(self, event):
        await self.send(text_data=json.dumps({
            'type': 'new_paid_order',
            'data': event['data']
        }))
    

    async def payment_success(self, event):
        await self.send(text_data=json.dumps({
            'type': 'payment_success',
            'data': event['data']
        }))
    

    async def order_accepted(self, event):
        await self.send(text_data=json.dumps({
            'type': 'order_accepted',
            'data': event['data']
        }))
    

    async def order_status_updated(self, event):
        await self.send(text_data=json.dumps({
            'type': 'order_status_updated',
            'data': event['data']
        }))

    async def new_message(self, event):
        await self.send(text_data=json.dumps({
            'type': 'new_message',
            'data': event['data']
        }))
    

    async def notification(self, event):
        await self.send(text_data=json.dumps({
            'type': 'notification',
            'data': event['data']
        }))