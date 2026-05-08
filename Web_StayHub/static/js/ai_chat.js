document.addEventListener('DOMContentLoaded', function() {
    const chatToggle = document.getElementById('aiChatToggle');
    const chatWindow = document.getElementById('aiChatWindow');
    const chatClose = document.getElementById('aiChatClose');
    const chatInput = document.getElementById('aiChatInput');
    const chatSend = document.getElementById('aiChatSend');
    const chatBody = document.getElementById('aiChatBody');

    // Toggle Chat Window
    chatToggle.addEventListener('click', () => {
        chatWindow.style.display = chatWindow.style.display === 'flex' ? 'none' : 'flex';
        if (chatWindow.style.display === 'flex') {
            chatInput.focus();
        }
    });

    chatClose.addEventListener('click', () => {
        chatWindow.style.display = 'none';
    });

    // Send Message Function
    async function sendMessage() {
        const message = chatInput.value.trim();
        if (!message) return;

        // Add user message to UI
        addMessage(message, 'user');
        chatInput.value = '';

        // Show typing indicator
        const typingId = addTypingIndicator();

        try {
            const response = await fetch('/ai-chat/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({ message: message })
            });

            const data = await response.json();
            removeTypingIndicator(typingId);

            if (data.message) {
                addMessage(data.message, 'bot', data.recommendations);
            } else {
                addMessage("Xin lỗi, mình gặp chút trục trặc. Bạn thử lại nhé!", 'bot');
            }

        } catch (error) {
            console.error('AI Chat Error:', error);
            removeTypingIndicator(typingId);
            addMessage("Không thể kết nối với StayHub AI. Kiểm tra mạng xem sao bạn nhé!", 'bot');
        }
    }

    function addMessage(text, side, recommendations = []) {
        const msgDiv = document.createElement('div');
        msgDiv.className = `chat-msg ${side}`;
        msgDiv.textContent = text;
        chatBody.appendChild(msgDiv);

        if (recommendations && recommendations.length > 0) {
            recommendations.forEach(rec => {
                const recCard = document.createElement('div');
                recCard.className = 'recommendation-card';
                recCard.innerHTML = `
                    <a href="${rec.url}">
                        <span class="rec-title">${rec.title}</span>
                        <div class="rec-meta">
                            <span>${rec.price}</span>
                            <span>${rec.location}</span>
                        </div>
                    </a>
                `;
                chatBody.appendChild(recCard);
            });
        }

        // Scroll to bottom
        chatBody.scrollTop = chatBody.scrollHeight;
    }

    function addTypingIndicator() {
        const id = 'typing-' + Date.now();
        const typingDiv = document.createElement('div');
        typingDiv.id = id;
        typingDiv.className = 'chat-msg bot typing';
        typingDiv.textContent = 'StayHub AI đang suy nghĩ...';
        chatBody.appendChild(typingDiv);
        chatBody.scrollTop = chatBody.scrollHeight;
        return id;
    }

    function removeTypingIndicator(id) {
        const el = document.getElementById(id);
        if (el) el.remove();
    }

    // Event Listeners for sending
    chatSend.addEventListener('click', sendMessage);
    chatInput.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') sendMessage();
    });
});
