// BadMen Chat - Complete Production-Ready SPA
// Windows 95 Edition

const API_BASE = window.location.origin + '/api';
const WS_BASE = window.location.origin.replace('http', 'ws') + '/api/ws';

// Global State
let authToken = localStorage.getItem('token');
let currentUser = null;
let typingTimer = null;
let stopTypingTimer = null;
let isTyping = false;
const TYPING_DELAY = 500; // ms before sending typing_start
const STOP_TYPING_DELAY = 2000; // ms of inactivity before sending typing_stop
let ws = null;
let activeChat = null; // { type: 'private'|'group', id: number, name: string, avatar: string }
let displayedMessageIds = new Set();
let searchTimeout = null;
let selectedImageBlob = null;
let selectedImagePreviewURL = null;

// =========================
// IMAGE PROCESSING UTILITY
// =========================

/**
 * Procesa una imagen: redimensiona a máximo 1024x1024 y convierte a WebP
 * Mantiene las proporciones de la imagen original
 * @param {File} file - Archivo de imagen a procesar
 * @param {number} maxSize - Tamaño máximo (ancho/alto)
 * @param {number} quality - Calidad WebP (0-1)
 * @returns {Promise<{blob: Blob, width: number, height: number}>}
 */
async function processImage(file, maxSize = 1024, quality = 0.85) {
    log('INFO', 'image', `Processing image: ${file.name}, size: ${file.size} bytes`);

    return new Promise((resolve, reject) => {
        // Validar tipo de archivo
        if (!file.type.startsWith('image/')) {
            log('ERROR', 'image', `Invalid file type: ${file.type}`);
            reject(new Error('El archivo debe ser una imagen'));
            return;
        }

        // Crear FileReader para leer la imagen
        const reader = new FileReader();

        reader.onload = (e) => {
            const img = new Image();

            img.onload = () => {
                log('DEBUG', 'image', `Original dimensions: ${img.width}x${img.height}`);

                // Calcular nuevas dimensiones manteniendo proporciones
                let width = img.width;
                let height = img.height;

                if (width > maxSize || height > maxSize) {
                    if (width > height) {
                        height = Math.round((height * maxSize) / width);
                        width = maxSize;
                    } else {
                        width = Math.round((width * maxSize) / height);
                        height = maxSize;
                    }
                }

                log('INFO', 'image', `Resized dimensions: ${width}x${height}`);

                // Crear canvas y redimensionar
                const canvas = document.createElement('canvas');
                canvas.width = width;
                canvas.height = height;

                const ctx = canvas.getContext('2d');
                ctx.imageSmoothingEnabled = true;
                ctx.imageSmoothingQuality = 'high';
                ctx.drawImage(img, 0, 0, width, height);

                // Convertir a WebP
                canvas.toBlob(
                    (blob) => {
                        if (!blob) {
                            log('ERROR', 'image', 'Failed to convert image to WebP');
                            reject(new Error('Error al procesar la imagen'));
                            return;
                        }

                        log('INFO', 'image', `Processed image size: ${blob.size} bytes (${Math.round((blob.size / file.size) * 100)}% of original)`);
                        resolve({ blob, width, height });
                    },
                    'image/webp',
                    quality
                );
            };

            img.onerror = () => {
                log('ERROR', 'image', 'Failed to load image');
                reject(new Error('Error al cargar la imagen'));
            };

            img.src = e.target.result;
        };

        reader.onerror = () => {
            log('ERROR', 'image', 'Failed to read file');
            reject(new Error('Error al leer el archivo'));
        };

        reader.readAsDataURL(file);
    });
}

/**
 * Crea una URL temporal para previsualizar una imagen
 * @param {Blob} blob - Blob de la imagen
 * @returns {string} URL temporal
 */
function createImagePreviewURL(blob) {
    return URL.createObjectURL(blob);
}

/**
 * Libera una URL temporal de previsualización
 * @param {string} url - URL a liberar
 */
function revokeImagePreviewURL(url) {
    URL.revokeObjectURL(url);
}

// =========================
// UTILITY FUNCTIONS
// =========================

// Generate Windows 95 style default avatars
function getDefaultAvatar(text, index = 0) {
    const colors = [
        { bg: '#008080', fg: '#ffffff' }, // Teal
        { bg: '#800080', fg: '#ffffff' }, // Purple
        { bg: '#c0c0c0', fg: '#000000' }, // Gray (classic Win95)
        { bg: '#000080', fg: '#ffffff' }, // Navy
        { bg: '#808000', fg: '#ffffff' }, // Olive
        { bg: '#800000', fg: '#ffffff' }  // Maroon
    ];

    const colorIndex = index % colors.length;
    const color = colors[colorIndex];
    const initial = (text || '?').charAt(0).toUpperCase();

    return `data:image/svg+xml,%3Csvg xmlns="http://www.w3.org/2000/svg" width="100" height="100"%3E%3Crect fill="${encodeURIComponent(color.bg)}" width="100" height="100"/%3E%3Ctext x="50" y="65" font-family="MS Sans Serif,Arial" font-size="48" font-weight="bold" fill="${encodeURIComponent(color.fg)}" text-anchor="middle"%3E${initial}%3C/text%3E%3C/svg%3E`;
}

const DEFAULT_AVATAR = getDefaultAvatar('?', 0);

// Convert backend file path to full URL
function getImageUrl(path) {
    if (!path) return null;
    if (path.startsWith('data:')) return path; // Already a data URL
    if (path.startsWith('http')) return path; // Already a full URL
    // Si ya tiene /uploads, retornar tal cual
    if (path.startsWith('/uploads')) return path;
    // Si no, agregar /uploads
    return `/uploads${path.startsWith('/') ? '' : '/'}${path}`; // Prepend /uploads to backend path
}

function showNotification(title, message, isError = false) {
    const notifDiv = document.createElement('div');
    notifDiv.className = 'modal active';
    notifDiv.innerHTML = `
        <div class="window modal-window">
            <div class="title-bar">
                <div class="title-bar-text">${title}</div>
                <div class="title-bar-controls">
                    <button class="close-notification-btn">X</button>
                </div>
            </div>
            <div class="window-body">
                <p style="margin-bottom: 15px;">${message}</p>
                <div style="text-align: center;">
                    <button class="ok-notification-btn">OK</button>
                </div>
            </div>
        </div>
    `;
    document.body.appendChild(notifDiv);

    // Add event listeners properly
    const closeBtn = notifDiv.querySelector('.close-notification-btn');
    const okBtn = notifDiv.querySelector('.ok-notification-btn');

    const removeNotif = () => {
        if (notifDiv && notifDiv.parentElement) {
            notifDiv.remove();
        }
    };

    if (closeBtn) closeBtn.addEventListener('click', removeNotif);
    if (okBtn) okBtn.addEventListener('click', removeNotif);

    // Also allow clicking the overlay to close
    notifDiv.addEventListener('click', (e) => {
        if (e.target === notifDiv) {
            removeNotif();
        }
    });

    setTimeout(removeNotif, 8000);
}

function showError(message) {
    showNotification('Error', message, true);
}

function showSuccess(message) {
    showNotification('Success', message, false);
}

// Logging helper con timestamp
function log(level, module, message, data = null) {
    const timestamp = new Date().toISOString().replace('T', ' ').substring(0, 19);
    const logMessage = `[${timestamp}] [${level}] [${module}] ${message}`;

    if (data) {
        console.log(logMessage, data);
    } else {
        console.log(logMessage);
    }
}

async function loadVersion() {
    try {
        const response = await fetch(`${API_BASE}/version/`);
        if (response.ok) {
            const data = await response.json();
            const indicator = document.getElementById('version-indicator');
            if (indicator) {
                indicator.textContent = `v${data.version}`;
            }
        }
    } catch (error) {
        console.error('Failed to load version:', error);
    }
}

function formatTime(dateString) {
    const date = new Date(dateString);
    return date.toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit' });
}

// =========================
// API FUNCTIONS
// =========================

async function apiCall(endpoint, options = {}) {
    const headers = {
        'Content-Type': 'application/json',
        ...options.headers
    };

    if (authToken) {
        headers['Authorization'] = `Bearer ${authToken}`;
    }

    const method = options.method || 'GET';
    const url = `${API_BASE}${endpoint}`;
    log('INFO', 'api', `${method} ${url}`, options.body ? JSON.parse(options.body) : null);

    try {
        const response = await fetch(url, {
            ...options,
            headers
        });

        log('INFO', 'api', `Response ${response.status} from ${url}`);

        if (response.status === 401) {
            log('WARN', 'api', 'Unauthorized (401) - logging out');
            logout();
            return null;
        }

        return response;
    } catch (error) {
        log('ERROR', 'api', `Request failed to ${url}`, error);
        showError('Connection error. Please try again.');
        return null;
    }
}

async function apiUpload(endpoint, formData) {
    const headers = {};

    if (authToken) {
        headers['Authorization'] = `Bearer ${authToken}`;
    }

    try {
        const response = await fetch(`${API_BASE}${endpoint}`, {
            method: 'POST',
            headers,
            body: formData
        });

        if (response.status === 401) {
            logout();
            return null;
        }

        return response;
    } catch (error) {
        console.error('Upload Error:', error);
        showError('Upload failed. Please try again.');
        return null;
    }
}

// =========================
// AUTH FUNCTIONS
// =========================

async function handleLogin(email, password) {
    const response = await apiCall('/auth/login', {
        method: 'POST',
        body: JSON.stringify({ email, password })
    });

    if (!response) return;

    const data = await response.json();

    if (response.ok) {
        authToken = data.access_token;
        localStorage.setItem('token', authToken);
        await loadCurrentUser();
        showSuccess('Login successful! Welcome to BadMen Chat.');
        setTimeout(() => {
            document.getElementById('auth-screen').style.display = 'none';
            document.getElementById('app-screen').style.display = 'flex';
            initializeApp();
        }, 1000);
    } else {
        if (response.status === 403) {
            showError('Email not verified. Please check your email and click the verification link.');
        } else {
            showError(data.detail || 'Invalid credentials');
        }
    }
}

async function handleRegister(nickname, email, password, confirmPassword) {
    if (password !== confirmPassword) {
        showError('Passwords do not match');
        return;
    }

    if (password.length < 8) {
        showError('Password must be at least 8 characters');
        return;
    }

    const response = await apiCall('/auth/register', {
        method: 'POST',
        body: JSON.stringify({ nickname, email, password })
    });

    if (!response) return;

    const data = await response.json();

    if (response.ok) {
        showSuccess('Registration successful! Please check your email to verify your account.<br><br>If you are in development mode, check the backend logs for the verification link.');
        document.getElementById('register-form').reset();
        document.getElementById('login-tab-btn').click();
    } else {
        showError(data.detail || 'Registration failed');
    }
}

function logout() {
    authToken = null;
    currentUser = null;
    localStorage.removeItem('token');
    if (ws) {
        ws.close();
        ws = null;
    }
    displayedMessageIds.clear();
    document.getElementById('app-screen').style.display = 'none';
    document.getElementById('auth-screen').style.display = 'flex';
}

async function loadCurrentUser() {
    const response = await apiCall('/users/me');
    if (response && response.ok) {
        currentUser = await response.json();
        updateProfileDisplay();
    }
}

function updateProfileDisplay() {
    if (!currentUser) return;

    const profileNickname = document.getElementById('profile-nickname');
    const profileEmail = document.getElementById('profile-email');
    const profileAvatar = document.getElementById('profile-avatar');

    if (profileNickname) profileNickname.textContent = currentUser.nickname;
    if (profileEmail) profileEmail.textContent = currentUser.email;
    if (profileAvatar) profileAvatar.src = getImageUrl(currentUser.profile_picture) || getDefaultAvatar(currentUser.nickname, currentUser.id);
}

// =========================
// WEBSOCKET
// =========================

function connectWebSocket() {
    if (!authToken) return;

    log('INFO', 'websocket', 'Attempting to connect WebSocket');
    ws = new WebSocket(`${WS_BASE}?token=${authToken}`);

    ws.onopen = () => {
        log('INFO', 'websocket', 'WebSocket connected successfully');
        document.getElementById('connection-status').textContent = 'Connected';
    };

    ws.onmessage = (event) => {
        const data = JSON.parse(event.data);
        log('INFO', 'websocket', 'Message received', data);

        // Handle confirmation messages (don't display)
        if (data.status === 'sent' || data.type === 'sent') {
            log('DEBUG', 'websocket', 'Ignoring confirmation message');
            return;
        }

        // Handle typing indicators
        if (data.type === 'typing_start' || data.type === 'typing_stop') {
            handleTypingIndicator(data);
            return;
        }

        // Handle chat messages
        if (data.type === 'private' || data.type === 'group') {
            handleIncomingMessage(data);
        }
    };

    ws.onclose = () => {
        log('INFO', 'websocket', 'WebSocket disconnected, attempting reconnection in 3s');
        document.getElementById('connection-status').textContent = 'Disconnected';
        setTimeout(() => {
            if (authToken) connectWebSocket();
        }, 3000);
    };

    ws.onerror = (error) => {
        log('ERROR', 'websocket', 'WebSocket error occurred', error);
    };
}

function handleIncomingMessage(message) {
    // Deduplicate
    const messageKey = `${message.type}-${message.id}`;
    if (displayedMessageIds.has(messageKey)) {
        log('DEBUG', 'chat', `Message ${messageKey} already displayed, skipping`);
        return;
    }
    displayedMessageIds.add(messageKey);
    log('INFO', 'chat', `New incoming message from ${message.sender.nickname}`, message);

    // Display if in active chat
    if (activeChat) {
        const isRelevant = (
            (message.type === 'private' && activeChat.type === 'private' && message.chat_id === activeChat.id) ||
            (message.type === 'group' && activeChat.type === 'group' && message.group_id === activeChat.id)
        );

        if (isRelevant) {
            log('DEBUG', 'chat', 'Message is relevant to active chat, appending');
            appendMessageToChat(message);
        } else {
            log('DEBUG', 'chat', 'Message not relevant to active chat');
        }
    } else {
        log('DEBUG', 'chat', 'No active chat, message will not be displayed');
    }

    // Refresh chat list
    loadChatsList();
}

function sendMessage(content, imageUrl = null) {
    if (!ws || ws.readyState !== WebSocket.OPEN) {
        log('ERROR', 'chat', 'WebSocket not open, cannot send message');
        showError('Conexión perdida. Reconectando...');
        return;
    }
    if (!content.trim() && !imageUrl) {
        log('WARN', 'chat', 'Empty content and no image, skipping send');
        return;
    }
    if (!activeChat) {
        log('WARN', 'chat', 'No active chat, skipping send');
        return;
    }

    const message = {
        type: activeChat.type,
        content: content.trim() || "",
        image_url: imageUrl
    };

    if (activeChat.type === 'private') {
        message.chat_id = activeChat.id;
    } else {
        message.group_id = activeChat.id;
    }

    log('INFO', 'chat', `Sending message to ${activeChat.type} chat (has_image: ${!!imageUrl})`, message);
    ws.send(JSON.stringify(message));

    // Stop typing indicator when message is sent
    sendTypingIndicator('typing_stop');
}

function sendTypingIndicator(type) {
    if (!ws || ws.readyState !== WebSocket.OPEN || !activeChat) {
        return;
    }

    const message = {
        type: type // 'typing_start' or 'typing_stop'
    };

    if (activeChat.type === 'private') {
        message.chat_id = activeChat.id;
    } else {
        message.group_id = activeChat.id;
    }

    log('DEBUG', 'typing', `Sending ${type} indicator for ${activeChat.type} chat ${activeChat.id}`);
    ws.send(JSON.stringify(message));
}

function handleTypingIndicator(data) {
    // Only show typing indicator if it's for the active chat
    if (!activeChat) return;

    const isRelevant = (
        (data.chat_id && activeChat.type === 'private' && data.chat_id === activeChat.id) ||
        (data.group_id && activeChat.type === 'group' && data.group_id === activeChat.id)
    );

    if (!isRelevant) {
        log('DEBUG', 'typing', 'Typing indicator not relevant to active chat');
        return;
    }

    const typingIndicator = document.getElementById('typing-indicator');
    if (!typingIndicator) {
        log('WARN', 'typing', 'Typing indicator element not found in DOM');
        return;
    }

    if (data.type === 'typing_start') {
        typingIndicator.textContent = `${data.user.nickname} is typing...`;
        typingIndicator.style.display = 'block';
        log('DEBUG', 'typing', `${data.user.nickname} started typing`);
    } else if (data.type === 'typing_stop') {
        typingIndicator.style.display = 'none';
        log('DEBUG', 'typing', `${data.user.nickname} stopped typing`);
    }
}

function setupTypingIndicator() {
    const messageInput = document.getElementById('message-input');
    if (!messageInput) {
        log('WARN', 'typing', 'Message input not found, cannot setup typing indicator');
        return;
    }

    messageInput.addEventListener('input', () => {
        if (!activeChat) return;

        // Clear existing timers
        if (typingTimer) clearTimeout(typingTimer);
        if (stopTypingTimer) clearTimeout(stopTypingTimer);

        // Send typing_start after TYPING_DELAY if not already typing
        if (!isTyping) {
            typingTimer = setTimeout(() => {
                isTyping = true;
                sendTypingIndicator('typing_start');
                log('DEBUG', 'typing', 'User started typing');
            }, TYPING_DELAY);
        }

        // Send typing_stop after STOP_TYPING_DELAY of inactivity
        stopTypingTimer = setTimeout(() => {
            if (isTyping) {
                isTyping = false;
                sendTypingIndicator('typing_stop');
                log('DEBUG', 'typing', 'User stopped typing (timeout)');
            }
        }, STOP_TYPING_DELAY);
    });

    log('INFO', 'typing', 'Typing indicator event listeners set up successfully');
}

// =========================
// UI NAVIGATION
// =========================

function initializeApp() {
    connectWebSocket();
    setupTypingIndicator();
    setupImageHandlers();
    switchSection('chats');
    loadChatsList();
}

function switchSection(sectionName) {
    // Si cambia de sección y hay un chat activo, limpiar el estado
    if (sectionName !== 'chats' && activeChat) {
        if (ws && ws.readyState === WebSocket.OPEN) {
            ws.send(JSON.stringify({ type: 'clear_active_chat' }));
            log('DEBUG', 'chat', 'Sent clear_active_chat notification (switched section)');
        }
        activeChat = null;
    }

    // Update tabs
    document.querySelectorAll('.main-tabs button').forEach(btn => {
        btn.classList.remove('active');
        btn.setAttribute('aria-selected', 'false');
    });
    document.querySelector(`[data-tab="${sectionName}"]`).classList.add('active');
    document.querySelector(`[data-tab="${sectionName}"]`).setAttribute('aria-selected', 'true');

    // Update sections
    document.querySelectorAll('.section').forEach(sec => {
        sec.classList.remove('active');
    });
    document.getElementById(`${sectionName}-section`).classList.add('active');

    // Load section data
    switch (sectionName) {
        case 'chats':
            loadChatsList();
            break;
        case 'users':
            loadOnlineUsers();
            break;
        case 'friends':
            loadFriendsData();
            break;
        case 'groups':
            loadGroupsData();
            break;
        case 'profile':
            updateProfileDisplay();
            break;
    }

    document.getElementById('status-text').textContent = `Section: ${sectionName.charAt(0).toUpperCase() + sectionName.slice(1)}`;
}

function switchSubTab(tabName) {
    const parent = document.querySelector('#friends-section .tabs');

    parent.querySelectorAll('.sub-tabs button').forEach(btn => {
        btn.classList.remove('active');
        btn.setAttribute('aria-selected', 'false');
    });
    parent.querySelector(`[data-subtab="${tabName}"]`).classList.add('active');
    parent.querySelector(`[data-subtab="${tabName}"]`).setAttribute('aria-selected', 'true');

    parent.querySelectorAll('.subtab-content').forEach(content => {
        content.classList.remove('active');
    });
    document.getElementById(`${tabName}-subtab`).classList.add('active');

    // Load data for subtab
    if (tabName === 'requests') loadFriendRequests();
    if (tabName === 'friends-list') loadFriendsList();
    if (tabName === 'sent-requests') loadSentRequests();
}

// =========================
// CHATS SECTION
// =========================

async function loadChatsList() {
    log('INFO', 'chats', 'Loading chats list');
    const response = await apiCall('/chats');
    if (!response || !response.ok) {
        log('ERROR', 'chats', 'Failed to load chats list');
        return;
    }

    const data = await response.json();
    const chatList = document.getElementById('chat-list');

    // Handle both old format (array) and new format (object with private_chats and group_chats)
    let privateChats = [];
    let groupChats = [];

    if (Array.isArray(data)) {
        // Check if it's unified format (items have 'type' field)
        if (data.length > 0 && data[0].type) {
            // Unified format - separate by type
            privateChats = data.filter(item => item.type === 'private');
            groupChats = data.filter(item => item.type === 'group');
            log('DEBUG', 'chats', 'Using unified format (array with types)');
        } else {
            // Old format - just private chats
            privateChats = data;
            log('DEBUG', 'chats', 'Using old format (array)');
        }
    } else {
        // Object format
        privateChats = data.private_chats || [];
        groupChats = data.group_chats || [];
        log('DEBUG', 'chats', 'Using object format');
    }

    log('INFO', 'chats', `Loaded ${privateChats.length} private chats and ${groupChats.length} group chats`, {
        privateChats: privateChats.length,
        groupChats: groupChats.length
    });

    if (privateChats.length === 0 && groupChats.length === 0) {
        log('DEBUG', 'chats', 'No chats available, showing empty state');
        chatList.innerHTML = '<p class="empty-state">No conversations yet. Start chatting with friends!</p>';
        return;
    }

    chatList.innerHTML = '';

    // Render private chats
    privateChats.forEach(chat => {
        const div = document.createElement('div');
        div.className = 'chat-list-item';
        if (activeChat && activeChat.type === 'private' && activeChat.id === chat.id) {
            div.classList.add('active');
        }

        // Handle both unified format (chat.name, chat.avatar) and old format (chat.other_user)
        const userName = chat.name || chat.other_user?.nickname || 'Unknown';
        const userAvatar = chat.avatar || chat.other_user?.profile_picture;
        const isOnline = chat.is_online !== undefined ? chat.is_online : chat.other_user?.is_online;
        const hasMessages = chat.last_message_at !== null && chat.last_message_at !== undefined;

        // Badge de mensajes no leídos
        const unreadBadge = (chat.unread_count && chat.unread_count > 0)
            ? `<span class="unread-badge">${chat.unread_count}</span>`
            : '';

        div.innerHTML = `
            <img src="${getImageUrl(userAvatar) || DEFAULT_AVATAR}" alt="${userName}" class="avatar-small">
            <div style="flex: 1; min-width: 0;">
                <div style="font-weight: bold; font-size: 11px;">
                    ${userName}
                    ${unreadBadge}
                </div>
                <div style="font-size: 9px; color: ${isOnline ? '#008000' : '#808080'};">
                    ${isOnline ? 'Online' : 'Offline'}
                    ${!hasMessages ? ' <span style="color: #0000ff;">• New</span>' : ''}
                </div>
            </div>
        `;

        // For unified format, create a compatible otherUser object for openPrivateChat
        const otherUser = chat.other_user || {
            id: chat.other_user_id,
            nickname: userName,
            profile_picture: userAvatar,
            is_online: isOnline
        };

        div.onclick = () => openPrivateChat(chat.id, otherUser);
        chatList.appendChild(div);
    });

    // Render group chats
    groupChats.forEach(group => {
        const div = document.createElement('div');
        div.className = 'chat-list-item';
        if (activeChat && activeChat.type === 'group' && activeChat.id === group.id) {
            div.classList.add('active');
        }

        // Handle both unified format (group.avatar) and old format (group.profile_picture)
        const groupAvatar = group.avatar || group.profile_picture;

        // Badge de mensajes no leídos para grupos
        const unreadBadgeGroup = (group.unread_count && group.unread_count > 0)
            ? `<span class="unread-badge">${group.unread_count}</span>`
            : '';

        div.innerHTML = `
            <img src="${getImageUrl(groupAvatar) || getDefaultAvatar(group.name, group.id)}" alt="${group.name}" class="avatar-small">
            <div style="flex: 1; min-width: 0;">
                <div style="font-weight: bold; font-size: 11px;">
                    ${group.name}
                    <span class="chat-badge">GROUP</span>
                    ${unreadBadgeGroup}
                </div>
                <div style="font-size: 9px; color: #808080;">
                    ${group.member_count || 0} members
                </div>
            </div>
        `;
        div.onclick = () => openGroupChat(group.id, group);
        chatList.appendChild(div);
    });

    log('DEBUG', 'chats', 'Chats list rendered successfully');
}

async function openPrivateChat(chatId, otherUser) {
    log('INFO', 'chat', `Opening private chat with ${otherUser.nickname}`, { chatId, otherUser });

    activeChat = {
        type: 'private',
        id: chatId,
        name: otherUser.nickname,
        avatar: getImageUrl(otherUser.profile_picture) || DEFAULT_AVATAR,
        online: otherUser.is_online
    };

    // Notificar al servidor que este chat está activo
    if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({
            type: 'active_chat',
            chat_type: 'private',
            chat_id: chatId
        }));
        log('DEBUG', 'chat', `Sent active_chat notification for private chat ${chatId}`);
    }

    // Update UI
    document.querySelectorAll('.chat-list-item').forEach(item => item.classList.remove('active'));
    if (event && event.target) {
        const listItem = event.target.closest('.chat-list-item');
        if (listItem) listItem.classList.add('active');
    }

    document.getElementById('chat-empty').style.display = 'none';
    document.getElementById('chat-active').style.display = 'flex';
    document.getElementById('chat-name').textContent = activeChat.name;
    document.getElementById('chat-avatar').src = activeChat.avatar;
    document.getElementById('chat-status').textContent = activeChat.online ? 'Online' : 'Offline';
    document.getElementById('chat-status').className = activeChat.online ? 'status-text' : 'status-text offline';

    // Marcar chat como leído
    log('DEBUG', 'chat', `Marking chat ${chatId} as read`);
    await apiCall(`/chats/${chatId}/mark-read`, { method: 'POST' });

    // Load messages
    log('DEBUG', 'chat', `Loading message history for chat ${chatId}`);
    const response = await apiCall(`/chats/${chatId}/messages`);
    if (!response || !response.ok) {
        log('ERROR', 'chat', `Failed to load messages for chat ${chatId}`);
        return;
    }

    const messages = await response.json();
    log('INFO', 'chat', `Loaded ${messages.length} messages`, { count: messages.length, chatId });

    const chatMessages = document.getElementById('chat-messages');
    chatMessages.innerHTML = '';
    displayedMessageIds.clear();

    messages.forEach(msg => {
        const messageKey = `private-${msg.id}`;
        displayedMessageIds.add(messageKey);
        appendMessageToChat(msg);
    });

    log('DEBUG', 'chat', `Private chat with ${otherUser.nickname} opened successfully`);

    // Recargar lista de chats para actualizar el badge
    loadChatsList();
}

async function openGroupChat(groupId, groupData) {
    log('INFO', 'chat', `Opening group chat ${groupData.name}`, { groupId, groupData });

    activeChat = {
        type: 'group',
        id: groupId,
        name: groupData.name,
        avatar: getImageUrl(groupData.profile_picture) || getDefaultAvatar(groupData.name, groupId)
    };

    // Notificar al servidor que este grupo está activo
    if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({
            type: 'active_chat',
            chat_type: 'group',
            chat_id: groupId
        }));
        log('DEBUG', 'chat', `Sent active_chat notification for group ${groupId}`);
    }

    // Update UI
    document.querySelectorAll('.chat-list-item').forEach(item => item.classList.remove('active'));
    if (event && event.target) {
        const listItem = event.target.closest('.chat-list-item');
        if (listItem) listItem.classList.add('active');
    }

    document.getElementById('chat-empty').style.display = 'none';
    document.getElementById('chat-active').style.display = 'flex';
    document.getElementById('chat-name').textContent = activeChat.name;
    document.getElementById('chat-avatar').src = activeChat.avatar;
    // Groups don't show online/offline status
    document.getElementById('chat-status').textContent = 'Group Chat';
    document.getElementById('chat-status').className = 'status-text';

    // Marcar grupo como leído
    log('DEBUG', 'chat', `Marking group ${groupId} as read`);
    await apiCall(`/chats/groups/${groupId}/mark-read`, { method: 'POST' });

    // Load messages
    log('DEBUG', 'chat', `Loading message history for group ${groupId}`);
    const response = await apiCall(`/chats/groups/${groupId}/messages`);
    if (!response || !response.ok) {
        log('ERROR', 'chat', `Failed to load messages for group ${groupId}`);
        return;
    }

    const messages = await response.json();
    log('INFO', 'chat', `Loaded ${messages.length} messages for group`, { count: messages.length, groupId });

    const chatMessages = document.getElementById('chat-messages');
    chatMessages.innerHTML = '';
    displayedMessageIds.clear();

    messages.forEach(msg => {
        const messageKey = `group-${msg.id}`;
        displayedMessageIds.add(messageKey);
        appendMessageToChat(msg);
    });

    log('DEBUG', 'chat', `Group chat ${groupData.name} opened successfully`);

    // Recargar lista de chats para actualizar el badge
    loadChatsList();
}

function appendMessageToChat(message) {
    const chatMessages = document.getElementById('chat-messages');
    const messageDiv = document.createElement('div');
    messageDiv.className = 'message';

    const isOwn = message.sender.id === currentUser.id;
    if (isOwn) {
        messageDiv.classList.add('own');
    }

    // Crear HTML para imagen si existe
    let imageHTML = '';
    if (message.image_url) {
        imageHTML = `<img src="/uploads/${message.image_url}" alt="Image"
                         onclick="window.open(this.src, '_blank')"
                         onerror="this.style.display='none'; log('ERROR', 'image', 'Failed to load image: ${message.image_url}')">`;
    }

    // Contenido del mensaje (puede estar vacío si solo hay imagen)
    const contentHTML = message.content ? `<div class="message-content">${message.content}</div>` : '';

    messageDiv.innerHTML = `
        <div class="message-sender">
            ${message.sender.nickname}
            <span class="message-time">${formatTime(message.created_at)}</span>
        </div>
        ${contentHTML}
        ${imageHTML}
    `;

    chatMessages.appendChild(messageDiv);
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

async function handleMessageSubmit(e) {
    e.preventDefault();
    const input = document.getElementById('message-input');
    const content = input.value.trim();

    if (!content && !selectedImageBlob) return;
    if (!activeChat) return;

    try {
        let imageUrl = null;

        // Si hay imagen, subirla primero
        if (selectedImageBlob) {
            log('INFO', 'image', 'Uploading image before sending message');
            const formData = new FormData();
            formData.append('file', selectedImageBlob, 'image.webp');

            const response = await fetch(`${API_BASE}/uploads/message-image`, {
                method: 'POST',
                headers: {
                    'Authorization': `Bearer ${authToken}`
                },
                body: formData
            });

            if (!response.ok) {
                throw new Error('Error al subir imagen');
            }

            const data = await response.json();
            imageUrl = data.image_url;
            log('INFO', 'image', `Image uploaded successfully: ${imageUrl}`);
        }

        // Enviar mensaje con o sin imagen
        sendMessage(content, imageUrl);
        input.value = '';
        clearSelectedImage();

    } catch (error) {
        log('ERROR', 'image', `Error uploading image: ${error.message}`);
        showError('Error al enviar: ' + error.message);
    }
}

function clearSelectedImage() {
    if (selectedImagePreviewURL) {
        revokeImagePreviewURL(selectedImagePreviewURL);
    }
    selectedImageBlob = null;
    selectedImagePreviewURL = null;
    document.getElementById('image-input').value = '';
    document.getElementById('image-preview-container').style.display = 'none';
    log('DEBUG', 'image', 'Selected image cleared');
}

function setupImageHandlers() {
    const attachBtn = document.getElementById('attach-image-btn');
    const imageInput = document.getElementById('image-input');
    const removeBtn = document.getElementById('remove-image-btn');
    const previewContainer = document.getElementById('image-preview-container');
    const preview = document.getElementById('image-preview');

    if (!attachBtn || !imageInput || !removeBtn || !previewContainer || !preview) {
        log('WARN', 'image', 'Image handler elements not found');
        return;
    }

    attachBtn.addEventListener('click', () => {
        imageInput.click();
        log('DEBUG', 'image', 'Image input triggered');
    });

    imageInput.addEventListener('change', async (e) => {
        const file = e.target.files[0];
        if (!file) return;

        log('INFO', 'image', `Selected file: ${file.name}, size: ${file.size} bytes, type: ${file.type}`);

        try {
            // Procesar imagen (redimensionar y convertir a WebP)
            const {blob, width, height} = await processImage(file);
            selectedImageBlob = blob;

            // Crear URL para preview
            if (selectedImagePreviewURL) {
                revokeImagePreviewURL(selectedImagePreviewURL);
            }
            selectedImagePreviewURL = createImagePreviewURL(blob);

            // Mostrar preview
            preview.src = selectedImagePreviewURL;
            previewContainer.style.display = 'block';

            log('INFO', 'image', `Image processed: ${width}x${height}px, ${blob.size} bytes`);

        } catch (error) {
            log('ERROR', 'image', `Error processing image: ${error.message}`);
            showError(error.message);
            clearSelectedImage();
        }
    });

    removeBtn.addEventListener('click', () => {
        clearSelectedImage();
        showSuccess('Imagen eliminada');
    });

    log('INFO', 'image', 'Image handlers set up successfully');
}

// =========================
// USERS SECTION
// =========================

async function loadOnlineUsers() {
    const response = await apiCall('/users/all?skip=0&limit=20');
    if (!response || !response.ok) return;

    const users = await response.json();
    displayUsersList(users);
}

async function handleUserSearch(query) {
    if (!query.trim()) {
        loadOnlineUsers();
        return;
    }

    const response = await apiCall(`/users/search?query=${encodeURIComponent(query)}&skip=0&limit=20`);
    if (!response || !response.ok) return;

    const users = await response.json();
    displayUsersList(users);
}

function displayUsersList(users) {
    const usersList = document.getElementById('users-list');

    if (users.length === 0) {
        usersList.innerHTML = '<p class="empty-state">No users found</p>';
        return;
    }

    usersList.innerHTML = '';
    users.forEach(user => {
        // Skip rendering current user (prevent self-messaging)
        if (currentUser && user.id === currentUser.id) {
            log('DEBUG', 'users', `Skipping current user ${user.id} from user list`);
            return;
        }

        const card = document.createElement('div');
        card.className = 'user-card';
        card.innerHTML = `
            <img src="${getImageUrl(user.profile_picture) || getDefaultAvatar(user.nickname, user.id)}" alt="${user.nickname}" class="user-card-avatar">
            <div class="user-card-info">
                <div class="user-card-name">${user.nickname}</div>
                <div class="user-card-status ${user.is_online ? 'online' : ''}">${user.is_online ? 'Online' : 'Offline'}</div>
            </div>
            <div class="user-card-actions">
                <button onclick="sendFriendRequest(${user.id})">Add Friend</button>
                <button id="msg-btn-${user.id}" onclick="startChatWithUser(${user.id}, '${user.nickname.replace(/'/g, "\\'")}')">Message</button>
                <button onclick="blockUser(${user.id})">Block</button>
            </div>
        `;
        usersList.appendChild(card);
    });
}

async function sendFriendRequest(userId) {
    const response = await apiCall(`/friends/${userId}`, { method: 'POST' });
    if (!response) return;

    if (response.ok) {
        showSuccess('Friend request sent!');
        await loadOnlineUsers(); // Reload to update button states
    } else {
        const data = await response.json();
        showError(data.detail || 'Failed to send friend request');
    }
}

async function blockUser(userId) {
    const response = await apiCall(`/friends/block/${userId}`, { method: 'POST' });
    if (!response) return;

    if (response.ok) {
        showSuccess('User blocked');
        await loadOnlineUsers(); // Reload to update list
    } else {
        const data = await response.json();
        showError(data.detail || 'Failed to block user');
    }
}

// =========================
// FRIENDS SECTION
// =========================

async function loadFriendsData() {
    await loadFriendRequests();
    await loadFriendsList();
    await loadSentRequests();
}

async function loadFriendRequests() {
    log('INFO', 'friends', 'Loading friend requests');
    const response = await apiCall('/friends/requests');
    if (!response || !response.ok) {
        log('ERROR', 'friends', 'Failed to load friend requests');
        return;
    }

    const requests = await response.json();
    log('INFO', 'friends', `Loaded ${requests.length} friend requests`, { count: requests.length });

    const list = document.getElementById('friend-requests-list');

    if (requests.length === 0) {
        log('DEBUG', 'friends', 'No pending friend requests');
        list.innerHTML = '<p class="empty-state">No pending friend requests</p>';
        return;
    }

    list.innerHTML = '';
    requests.forEach(user => {
        const card = document.createElement('div');
        card.className = 'user-card';
        card.innerHTML = `
            <img src="${getImageUrl(user.profile_picture) || getDefaultAvatar(user.nickname, user.id)}" alt="${user.nickname}" class="user-card-avatar">
            <div class="user-card-info">
                <div class="user-card-name">${user.nickname}</div>
            </div>
            <div class="user-card-actions">
                <button onclick="acceptFriendRequest(${user.id})">Accept</button>
                <button onclick="rejectFriendRequest(${user.id})">Reject</button>
            </div>
        `;
        list.appendChild(card);
    });

    log('DEBUG', 'friends', 'Friend requests rendered successfully');
}

async function loadFriendsList() {
    log('INFO', 'friends', 'Loading friends list');
    const response = await apiCall('/friends');
    if (!response || !response.ok) {
        log('ERROR', 'friends', 'Failed to load friends list');
        return;
    }

    const friends = await response.json();
    log('INFO', 'friends', `Loaded ${friends.length} friends`, { count: friends.length, friends });

    const list = document.getElementById('friends-list');

    if (friends.length === 0) {
        log('DEBUG', 'friends', 'No friends available');
        list.innerHTML = '<p class="empty-state">No friends yet</p>';
        return;
    }

    list.innerHTML = '';
    friends.forEach(user => {
        const card = document.createElement('div');
        card.className = 'user-card';
        card.innerHTML = `
            <img src="${getImageUrl(user.profile_picture) || getDefaultAvatar(user.nickname, user.id)}" alt="${user.nickname}" class="user-card-avatar">
            <div class="user-card-info">
                <div class="user-card-name">${user.nickname}</div>
                <div class="user-card-status ${user.is_online ? 'online' : ''}">${user.is_online ? 'Online' : 'Offline'}</div>
            </div>
            <div class="user-card-actions">
                <button onclick="startChatWithUser(${user.id}, '${user.nickname.replace(/'/g, "\\'")}')">Message</button>
                <button onclick="removeFriend(${user.id})">Remove</button>
            </div>
        `;
        list.appendChild(card);
    });

    log('DEBUG', 'friends', 'Friends list rendered successfully');
}

async function loadSentRequests() {
    log('INFO', 'friends', 'Loading sent friend requests');
    const response = await apiCall('/friends/sent-requests');
    if (!response || !response.ok) {
        log('ERROR', 'friends', 'Failed to load sent friend requests');
        return;
    }

    const requests = await response.json();
    log('INFO', 'friends', `Loaded ${requests.length} sent friend requests`, { count: requests.length });

    const list = document.getElementById('sent-requests-list');

    if (requests.length === 0) {
        log('DEBUG', 'friends', 'No sent friend requests');
        list.innerHTML = '<p class="empty-state">No sent requests</p>';
        return;
    }

    list.innerHTML = '';
    requests.forEach(user => {
        const card = document.createElement('div');
        card.className = 'user-card';
        card.innerHTML = `
            <img src="${getImageUrl(user.profile_picture) || getDefaultAvatar(user.nickname, user.id)}" alt="${user.nickname}" class="user-card-avatar">
            <div class="user-card-info">
                <div class="user-card-name">${user.nickname}</div>
            </div>
            <div class="user-card-actions">
                <button onclick="cancelFriendRequest(${user.id})">Cancel</button>
            </div>
        `;
        list.appendChild(card);
    });

    log('DEBUG', 'friends', 'Sent requests rendered successfully');
}

async function acceptFriendRequest(userId) {
    log('INFO', 'friends', `Accepting friend request from user ${userId}`);
    const response = await apiCall(`/friends/${userId}/accept`, { method: 'POST' });
    if (!response) {
        log('ERROR', 'friends', `Failed to accept friend request from user ${userId}`);
        return;
    }

    if (response.ok) {
        log('INFO', 'friends', `Friend request from user ${userId} accepted successfully`);
        showSuccess('Friend request accepted!');
        await loadFriendsData();
        await loadChatsList(); // Recargar lista de chats
    } else {
        const data = await response.json();
        log('ERROR', 'friends', `Failed to accept friend request from user ${userId}`, data);
        showError(data.detail || 'Failed to accept request');
    }
}

async function rejectFriendRequest(userId) {
    const response = await apiCall(`/friends/reject/${userId}`, { method: 'POST' });
    if (!response) return;

    if (response.ok) {
        showSuccess('Friend request rejected');
        loadFriendsData();
    } else {
        const data = await response.json();
        showError(data.detail || 'Failed to reject request');
    }
}

async function removeFriend(userId) {
    const response = await apiCall(`/friends/${userId}`, { method: 'DELETE' });
    if (!response) return;

    if (response.ok) {
        showSuccess('Friend removed');
        loadFriendsData();
    } else {
        const data = await response.json();
        showError(data.detail || 'Failed to remove friend');
    }
}

async function cancelFriendRequest(userId) {
    const response = await apiCall(`/friends/reject/${userId}`, { method: 'POST' });
    if (!response) return;

    if (response.ok) {
        showSuccess('Request cancelled');
        loadFriendsData();
    } else {
        const data = await response.json();
        showError(data.detail || 'Failed to cancel request');
    }
}

async function startChatWithUser(userId, nickname) {
    log('INFO', 'chat', `Starting chat with user ${userId} (${nickname})`);

    // Prevent self-messaging (defensive check)
    if (currentUser && userId === currentUser.id) {
        log('WARNING', 'chat', 'Attempted to message self - preventing');
        showError('You cannot send messages to yourself');
        return;
    }

    // Get button element and show loading state
    const button = document.getElementById(`msg-btn-${userId}`);
    const originalText = button ? button.textContent : 'Message';
    const originalCursor = document.body.style.cursor;

    try {
        // Show loading state
        if (button) {
            button.disabled = true;
            button.textContent = 'Loading...';
        }
        document.body.style.cursor = 'wait';
        log('DEBUG', 'chat', 'Loading state activated');

        // Create or get existing chat
        const response = await apiCall(`/chats/${userId}`, { method: 'POST' });
        if (!response) {
            log('ERROR', 'chat', 'Failed to get response from create chat endpoint');
            showError('Failed to create chat');
            return;
        }

        if (!response.ok) {
            const errorData = await response.json();
            log('ERROR', 'chat', `Failed to create chat: ${errorData.detail}`);
            showError(errorData.detail || 'Failed to create chat');
            return;
        }

        const data = await response.json();
        const chatId = data.chat_id;
        log('INFO', 'chat', `Chat created/retrieved with ID: ${chatId}`);

        // Get full user details for the chat window
        const userResponse = await apiCall(`/users/${userId}`);
        if (!userResponse || !userResponse.ok) {
            log('ERROR', 'chat', `Failed to load user ${userId} details`);
            showError('Failed to load user details');
            return;
        }

        const otherUser = await userResponse.json();
        log('INFO', 'chat', `User details loaded: ${otherUser.nickname}`);

        // Switch to chats section
        switchSection('chats');
        log('DEBUG', 'chat', 'Switched to chats section');

        // Reload chat list to include the new/existing chat
        await loadChatsList();
        log('DEBUG', 'chat', 'Chat list reloaded');

        // Small delay to ensure DOM updates
        await new Promise(resolve => setTimeout(resolve, 100));

        // Open the chat
        await openPrivateChat(chatId, otherUser);
        log('INFO', 'chat', `Chat opened successfully with ${otherUser.nickname}`);

        showSuccess(`Chat with ${otherUser.nickname} opened!`);
    } catch (error) {
        log('ERROR', 'chat', `Exception in startChatWithUser: ${error.message}`, error);
        showError('An error occurred while starting the chat');
    } finally {
        // Restore button and cursor state
        if (button) {
            button.disabled = false;
            button.textContent = originalText;
        }
        document.body.style.cursor = originalCursor;
        log('DEBUG', 'chat', 'Loading state cleared');
    }
}

// =========================
// GROUPS SECTION
// =========================

// Variable to store current group ID for modals
let currentGroupId = null;

function switchGroupSubTab(tabName) {
    const parent = document.querySelector('#groups-section .tabs');

    parent.querySelectorAll('.sub-tabs button').forEach(btn => {
        btn.classList.remove('active');
        btn.setAttribute('aria-selected', 'false');
    });
    parent.querySelector(`[data-subtab="${tabName}"]`).classList.add('active');
    parent.querySelector(`[data-subtab="${tabName}"]`).setAttribute('aria-selected', 'true');

    parent.querySelectorAll('.subtab-content').forEach(content => {
        content.classList.remove('active');
    });
    document.getElementById(`${tabName}-subtab`).classList.add('active');

    // Load data for subtab
    if (tabName === 'my-admin-groups') loadMyAdminGroups();
    if (tabName === 'my-memberships') loadMyMemberships();
    if (tabName === 'requested-groups') loadRequestedGroups();
    if (tabName === 'all-groups') loadAllGroups();
}

async function loadGroupsData() {
    await loadMyAdminGroups();
    await loadMyMemberships();
    await loadRequestedGroups();
    await loadAllGroups();
}

async function loadMyAdminGroups() {
    const response = await apiCall('/groups/my-admin-groups');
    if (!response || !response.ok) return;

    const groups = await response.json();
    const list = document.getElementById('my-admin-groups-list');

    if (groups.length === 0) {
        list.innerHTML = '<p class="empty-state">You don\'t manage any groups yet</p>';
        return;
    }

    list.innerHTML = '';
    groups.forEach(group => {
        const card = document.createElement('div');
        card.className = 'group-card';
        card.innerHTML = `
            <img src="${getImageUrl(group.profile_picture) || getDefaultAvatar(group.name, group.id)}" alt="${group.name}" class="group-card-avatar">
            <div class="group-card-info">
                <div class="group-card-name">${group.name}</div>
                <div class="group-card-description">${group.description || 'No description'}</div>
            </div>
            <div class="group-card-actions">
                <button onclick="openManageMembersModal(${group.id})">Manage Members</button>
                <button onclick="openGroupRequestsModal(${group.id})">View Requests</button>
                <button onclick="openGroupChatFromList(${group.id}, '${group.name.replace(/'/g, "\\'")}', '${getImageUrl(group.profile_picture) || getDefaultAvatar(group.name, group.id)}')">View Chat</button>
            </div>
        `;
        list.appendChild(card);
    });
}

async function loadMyMemberships() {
    const response = await apiCall('/groups/my-memberships');
    if (!response || !response.ok) return;

    const groups = await response.json();
    const list = document.getElementById('my-memberships-list');

    if (groups.length === 0) {
        list.innerHTML = '<p class="empty-state">You are not a member of any groups yet</p>';
        return;
    }

    list.innerHTML = '';
    groups.forEach(group => {
        const card = document.createElement('div');
        card.className = 'group-card';
        card.innerHTML = `
            <img src="${getImageUrl(group.profile_picture) || getDefaultAvatar(group.name, group.id)}" alt="${group.name}" class="group-card-avatar">
            <div class="group-card-info">
                <div class="group-card-name">${group.name}</div>
                <div class="group-card-description">${group.description || 'No description'}</div>
            </div>
            <div class="group-card-actions">
                <button onclick="openGroupChatFromList(${group.id}, '${group.name.replace(/'/g, "\\'")}', '${getImageUrl(group.profile_picture) || getDefaultAvatar(group.name, group.id)}')">View Chat</button>
                <button onclick="leaveGroup(${group.id})">Leave Group</button>
            </div>
        `;
        list.appendChild(card);
    });
}

async function loadRequestedGroups() {
    const response = await apiCall('/groups/my-requests');
    if (!response || !response.ok) return;

    const groups = await response.json();
    const list = document.getElementById('requested-groups-list');

    if (groups.length === 0) {
        list.innerHTML = '<p class="empty-state">No pending join requests</p>';
        return;
    }

    list.innerHTML = '';
    groups.forEach(group => {
        const card = document.createElement('div');
        card.className = 'group-card';
        card.innerHTML = `
            <img src="${getImageUrl(group.profile_picture) || getDefaultAvatar(group.name, group.id)}" alt="${group.name}" class="group-card-avatar">
            <div class="group-card-info">
                <div class="group-card-name">${group.name}</div>
                <div class="group-card-description">${group.description || 'No description'}</div>
                <div class="group-card-description" style="color: #808000; font-weight: bold;">Pending approval</div>
            </div>
            <div class="group-card-actions">
                <button onclick="cancelJoinRequest(${group.id})">Cancel Request</button>
            </div>
        `;
        list.appendChild(card);
    });
}

async function loadAllGroups() {
    const response = await apiCall('/groups/');
    if (!response || !response.ok) return;

    const groups = await response.json();
    const list = document.getElementById('all-groups-list');

    if (groups.length === 0) {
        list.innerHTML = '<p class="empty-state">No groups available</p>';
        return;
    }

    list.innerHTML = '';
    groups.forEach(group => {
        const card = document.createElement('div');
        card.className = 'group-card';
        card.innerHTML = `
            <img src="${getImageUrl(group.profile_picture) || getDefaultAvatar(group.name, group.id)}" alt="${group.name}" class="group-card-avatar">
            <div class="group-card-info">
                <div class="group-card-name">${group.name}</div>
                <div class="group-card-description">${group.description || 'No description'}</div>
            </div>
            <div class="group-card-actions">
                <button onclick="joinGroup(${group.id})">Join</button>
            </div>
        `;
        list.appendChild(card);
    });
}

async function handleCreateGroup(e) {
    e.preventDefault();

    const name = document.getElementById('group-name').value;
    const description = document.getElementById('group-description').value;
    const photoFile = document.getElementById('group-photo').files[0];

    const response = await apiCall('/groups/', {
        method: 'POST',
        body: JSON.stringify({ name, description: description || null })
    });

    if (!response) return;

    if (response.ok) {
        const group = await response.json();

        // Upload photo if provided
        if (photoFile) {
            const formData = new FormData();
            formData.append('file', photoFile);
            await apiUpload(`/groups/${group.id}/profile-picture`, formData);
        }

        showSuccess('Group created successfully!');
        closeModal('create-group-modal');
        document.getElementById('create-group-form').reset();
        await loadGroupsData();
        await loadChatsList(); // Recargar lista de chats
    } else {
        const data = await response.json();
        showError(data.detail || 'Failed to create group');
    }
}

async function joinGroup(groupId) {
    const response = await apiCall(`/groups/${groupId}/join-request`, { method: 'POST' });
    if (!response) return;

    if (response.ok) {
        showSuccess('Join request sent successfully!');
        loadGroupsData();
    } else {
        const data = await response.json();
        showError(data.detail || 'Failed to send join request');
    }
}

async function leaveGroup(groupId) {
    const response = await apiCall(`/groups/${groupId}/leave`, { method: 'POST' });
    if (!response) return;

    if (response.ok) {
        showSuccess('You have left the group');
        loadGroupsData();
    } else {
        const data = await response.json();
        showError(data.detail || 'Failed to leave group');
    }
}

async function cancelJoinRequest(groupId) {
    const response = await apiCall(`/groups/${groupId}/cancel-request`, { method: 'POST' });
    if (!response) return;

    if (response.ok) {
        showSuccess('Join request cancelled');
        loadGroupsData();
    } else {
        const data = await response.json();
        showError(data.detail || 'Failed to cancel request');
    }
}

// Group Members Management
async function openManageMembersModal(groupId) {
    currentGroupId = groupId;
    openModal('manage-members-modal');
    await loadGroupMembers(groupId);
    await loadAvailableFriends(groupId);
}

async function loadGroupMembers(groupId) {
    const response = await apiCall(`/groups/${groupId}/members`);
    if (!response || !response.ok) return;

    const members = await response.json();
    const list = document.getElementById('current-members-list');

    if (members.length === 0) {
        list.innerHTML = '<p class="empty-state">No members yet</p>';
        return;
    }

    list.innerHTML = '';
    members.forEach(user => {
        const card = document.createElement('div');
        card.className = 'user-card';
        card.innerHTML = `
            <img src="${getImageUrl(user.profile_picture) || getDefaultAvatar(user.nickname, user.id)}" alt="${user.nickname}" class="user-card-avatar">
            <div class="user-card-info">
                <div class="user-card-name">${user.nickname}</div>
                <div class="user-card-status ${user.is_online ? 'online' : ''}">${user.is_online ? 'Online' : 'Offline'}</div>
            </div>
            <div class="user-card-actions">
                <button onclick="removeMemberFromGroup(${currentGroupId}, ${user.id})">Remove</button>
            </div>
        `;
        list.appendChild(card);
    });
}

async function loadAvailableFriends(groupId) {
    const response = await apiCall(`/groups/${groupId}/available-friends`);
    if (!response || !response.ok) return;

    const friends = await response.json();
    const list = document.getElementById('available-friends-list');

    if (friends.length === 0) {
        list.innerHTML = '<p class="empty-state">No friends available to add</p>';
        return;
    }

    list.innerHTML = '';
    friends.forEach(user => {
        const card = document.createElement('div');
        card.className = 'user-card';
        card.innerHTML = `
            <img src="${getImageUrl(user.profile_picture) || getDefaultAvatar(user.nickname, user.id)}" alt="${user.nickname}" class="user-card-avatar">
            <div class="user-card-info">
                <div class="user-card-name">${user.nickname}</div>
                <div class="user-card-status ${user.is_online ? 'online' : ''}">${user.is_online ? 'Online' : 'Offline'}</div>
            </div>
            <div class="user-card-actions">
                <button onclick="addMemberToGroup(${currentGroupId}, ${user.id})">Add</button>
            </div>
        `;
        list.appendChild(card);
    });
}

async function addMemberToGroup(groupId, userId) {
    const response = await apiCall(`/groups/${groupId}/add-member/${userId}`, { method: 'POST' });
    if (!response) return;

    if (response.ok) {
        showSuccess('Member added successfully!');
        await loadGroupMembers(groupId);
        await loadAvailableFriends(groupId);
    } else {
        const data = await response.json();
        showError(data.detail || 'Failed to add member');
    }
}

async function removeMemberFromGroup(groupId, userId) {
    const response = await apiCall(`/groups/${groupId}/members/${userId}`, { method: 'DELETE' });
    if (!response) return;

    if (response.ok) {
        showSuccess('Member removed successfully!');
        await loadGroupMembers(groupId);
        await loadAvailableFriends(groupId);
    } else {
        const data = await response.json();
        showError(data.detail || 'Failed to remove member');
    }
}

// Group Join Requests Management
async function openGroupRequestsModal(groupId) {
    currentGroupId = groupId;
    openModal('group-requests-modal');
    await loadGroupRequests(groupId);
}

async function loadGroupRequests(groupId) {
    const response = await apiCall(`/groups/${groupId}/join-requests`);
    if (!response || !response.ok) return;

    const requests = await response.json();
    const list = document.getElementById('group-requests-list');

    if (requests.length === 0) {
        list.innerHTML = '<p class="empty-state">No pending join requests</p>';
        return;
    }

    list.innerHTML = '';
    requests.forEach(user => {
        const card = document.createElement('div');
        card.className = 'user-card';
        card.innerHTML = `
            <img src="${getImageUrl(user.profile_picture) || getDefaultAvatar(user.nickname, user.id)}" alt="${user.nickname}" class="user-card-avatar">
            <div class="user-card-info">
                <div class="user-card-name">${user.nickname}</div>
            </div>
            <div class="user-card-actions">
                <button onclick="approveJoinRequest(${groupId}, ${user.id})">Approve</button>
                <button onclick="rejectJoinRequest(${groupId}, ${user.id})">Reject</button>
            </div>
        `;
        list.appendChild(card);
    });
}

async function approveJoinRequest(groupId, userId) {
    const response = await apiCall(`/groups/${groupId}/approve-request/${userId}`, { method: 'POST' });
    if (!response) return;

    if (response.ok) {
        showSuccess('Join request approved!');
        await loadGroupRequests(groupId);
        await loadChatsList(); // Recargar lista de chats
    } else {
        const data = await response.json();
        showError(data.detail || 'Failed to approve request');
    }
}

async function rejectJoinRequest(groupId, userId) {
    const response = await apiCall(`/groups/${groupId}/reject-request/${userId}`, { method: 'POST' });
    if (!response) return;

    if (response.ok) {
        showSuccess('Join request rejected');
        await loadGroupRequests(groupId);
    } else {
        const data = await response.json();
        showError(data.detail || 'Failed to reject request');
    }
}

// Helper function to open group chat from groups list
function openGroupChatFromList(groupId, groupName, groupAvatar) {
    switchSection('chats');
    // Wait a bit for section to switch, then open chat
    setTimeout(() => {
        openGroupChat(groupId, { id: groupId, name: groupName, profile_picture: groupAvatar });
    }, 100);
}

// =========================
// PROFILE SECTION
// =========================

async function handleEditProfile(e) {
    e.preventDefault();

    const nickname = document.getElementById('edit-nickname').value;
    const email = document.getElementById('edit-email').value;
    const currentPassword = document.getElementById('edit-current-password').value;
    const newPassword = document.getElementById('edit-new-password').value;

    const updateData = { nickname, email };

    if (currentPassword && newPassword) {
        updateData.password = newPassword;
    }

    const response = await apiCall('/users/me', {
        method: 'PUT',
        body: JSON.stringify(updateData)
    });

    if (!response) return;

    if (response.ok) {
        await loadCurrentUser();
        showSuccess('Profile updated successfully!');
        closeModal('edit-profile-modal');
    } else {
        const data = await response.json();
        showError(data.detail || 'Failed to update profile');
    }
}

async function handleChangeAvatar(e) {
    e.preventDefault();

    const file = document.getElementById('avatar-file').files[0];
    if (!file) return;

    const formData = new FormData();
    formData.append('file', file);

    const response = await apiUpload('/users/me/profile-picture', formData);
    if (!response) return;

    if (response.ok) {
        await loadCurrentUser();
        showSuccess('Avatar updated successfully!');
        closeModal('change-avatar-modal');
        document.getElementById('change-avatar-form').reset();
    } else {
        const data = await response.json();
        showError(data.detail || 'Failed to update avatar');
    }
}

// =========================
// MODAL FUNCTIONS
// =========================

function openModal(modalId) {
    const modal = document.getElementById(modalId);
    if (modal) {
        modal.classList.add('active');
    }
}

function closeModal(modalId) {
    const modal = document.getElementById(modalId);
    if (modal) {
        modal.classList.remove('active');
    }
}

// =========================
// EVENT LISTENERS
// =========================

document.addEventListener('DOMContentLoaded', async () => {
    await loadVersion();

    try {
        // Check for email verification
        const urlParams = new URLSearchParams(window.location.search);
        const verified = urlParams.get('verified');
        const tokenParam = urlParams.get('token');

        if (verified === 'success' && tokenParam) {
            authToken = tokenParam;
            localStorage.setItem('token', authToken);
            await loadCurrentUser();

            if (currentUser) {
                showSuccess(`Email verified successfully! Welcome, ${currentUser.nickname}!`);
                window.history.replaceState({}, document.title, window.location.pathname);
                document.getElementById('auth-screen').style.display = 'none';
                document.getElementById('app-screen').style.display = 'flex';
                initializeApp();
            }
        } else if (verified === 'success') {
            showSuccess('Email verified! You can now log in.');
            window.history.replaceState({}, document.title, window.location.pathname);
        } else if (verified === 'error') {
            showError('Email verification failed. The link may be invalid or expired.');
            window.history.replaceState({}, document.title, window.location.pathname);
        }
    } catch (error) {
        console.error('Error during initialization:', error);
    }

    // Auth tab switching
    document.getElementById('login-tab-btn').onclick = () => {
        document.querySelectorAll('#auth-screen .tabs button').forEach(b => {
            b.classList.remove('active');
            b.setAttribute('aria-selected', 'false');
        });
        document.getElementById('login-tab-btn').classList.add('active');
        document.getElementById('login-tab-btn').setAttribute('aria-selected', 'true');
        document.querySelectorAll('#auth-screen .tab-content').forEach(c => c.classList.remove('active'));
        document.getElementById('login-tab').classList.add('active');
    };

    document.getElementById('register-tab-btn').onclick = () => {
        document.querySelectorAll('#auth-screen .tabs button').forEach(b => {
            b.classList.remove('active');
            b.setAttribute('aria-selected', 'false');
        });
        document.getElementById('register-tab-btn').classList.add('active');
        document.getElementById('register-tab-btn').setAttribute('aria-selected', 'true');
        document.querySelectorAll('#auth-screen .tab-content').forEach(c => c.classList.remove('active'));
        document.getElementById('register-tab').classList.add('active');
    };

    // Login form
    document.getElementById('login-form').onsubmit = async (e) => {
        e.preventDefault();
        const email = document.getElementById('login-email').value;
        const password = document.getElementById('login-password').value;
        await handleLogin(email, password);
    };

    // Register form
    document.getElementById('register-form').onsubmit = async (e) => {
        e.preventDefault();
        const nickname = document.getElementById('register-nickname').value;
        const email = document.getElementById('register-email').value;
        const password = document.getElementById('register-password').value;
        const confirmPassword = document.getElementById('register-confirm-password').value;
        await handleRegister(nickname, email, password, confirmPassword);
    };

    // Main navigation
    document.querySelectorAll('.main-tabs button').forEach(btn => {
        btn.onclick = () => switchSection(btn.dataset.tab);
    });

    // Friends sub-tabs
    document.querySelectorAll('#friends-section .sub-tabs button').forEach(btn => {
        btn.onclick = () => switchSubTab(btn.dataset.subtab);
    });

    // Groups sub-tabs
    document.querySelectorAll('#groups-section .sub-tabs button').forEach(btn => {
        btn.onclick = () => switchGroupSubTab(btn.dataset.subtab);
    });

    // Logout
    document.getElementById('logout-btn').onclick = logout;

    // Message form
    document.getElementById('message-form').onsubmit = handleMessageSubmit;

    // User search
    document.getElementById('user-search').oninput = (e) => {
        clearTimeout(searchTimeout);
        searchTimeout = setTimeout(() => {
            handleUserSearch(e.target.value);
        }, 300);
    };

    // Create group button
    document.getElementById('create-group-btn').onclick = () => {
        document.getElementById('create-group-form').reset();
        openModal('create-group-modal');
    };

    // Create group form
    document.getElementById('create-group-form').onsubmit = handleCreateGroup;

    // Edit profile button
    document.getElementById('edit-profile-btn').onclick = () => {
        document.getElementById('edit-nickname').value = currentUser.nickname;
        document.getElementById('edit-email').value = currentUser.email;
        document.getElementById('edit-current-password').value = '';
        document.getElementById('edit-new-password').value = '';
        openModal('edit-profile-modal');
    };

    // Edit profile form
    document.getElementById('edit-profile-form').onsubmit = handleEditProfile;

    // Change avatar button
    document.getElementById('change-avatar-btn').onclick = () => {
        document.getElementById('change-avatar-form').reset();
        openModal('change-avatar-modal');
    };

    // Change avatar form
    document.getElementById('change-avatar-form').onsubmit = handleChangeAvatar;

    // Modal close buttons
    document.querySelectorAll('.modal-close').forEach(btn => {
        btn.onclick = () => {
            const modal = btn.closest('.modal');
            if (modal) modal.classList.remove('active');
        };
    });

    // Check if already logged in
    if (authToken) {
        await loadCurrentUser();
        if (currentUser) {
            document.getElementById('auth-screen').style.display = 'none';
            document.getElementById('app-screen').style.display = 'flex';
            initializeApp();
        } else {
            authToken = null;
            localStorage.removeItem('token');
        }
    }
});
