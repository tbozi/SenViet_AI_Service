import contextvars
current_session_id = contextvars.ContextVar('current_session_id', default=None)
current_user_message = contextvars.ContextVar('current_user_message', default="")
current_chat_history = contextvars.ContextVar('current_chat_history', default=[])
