document.addEventListener('DOMContentLoaded', function() {
    // Chat functionality
    const chatMessages = document.getElementById('chatMessages');
    const userInput = document.getElementById('userInput');
    const sendButton = document.getElementById('sendButton');
    
    // Admin functionality
    const addFaqForm = document.getElementById('addFaqForm');
    const editFaqForm = document.getElementById('editFaqForm');
    const editModal = document.getElementById('editModal');
    const closeModal = document.querySelector('.close');
    
    if (userInput && sendButton) {
        // Scroll to bottom of chat
        function scrollToBottom() {
            chatMessages.scrollTop = chatMessages.scrollHeight;
        }
        
        scrollToBottom();
        
        // Send message function
        function sendMessage() {
            const message = userInput.value.trim();
            if (message === '') return;
            
            // Add user message to chat
            addMessageToChat('user', message);
            userInput.value = '';
            
            // Show typing indicator
            const typingIndicator = document.createElement('div');
            typingIndicator.className = 'message ai-message';
            typingIndicator.id = 'typing-indicator';
            typingIndicator.innerHTML = `
                <div class="message-content">
                    <div class="typing">
                        <span></span>
                        <span></span>
                        <span></span>
                    </div>
                </div>
            `;
            chatMessages.appendChild(typingIndicator);
            scrollToBottom();
            
            // Send to server and get AI response
            fetch('/send_message', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ message: message })
            })
            .then(response => response.json())
            .then(data => {
                // Remove typing indicator
                const indicator = document.getElementById('typing-indicator');
                if (indicator) indicator.remove();
                
                if (data.status === 'success') {
                    addMessageToChat('ai', data.response);
                    if (data.media && Array.isArray(data.media.items) && data.media.items.length > 0) {
                        addCampusGallery(data.media);
                    } else if (data.media && data.media.instagram_url) {
                        addCampusGallery(data.media);
                    }
                } else {
                    addMessageToChat('ai', 'Sorry, I encountered an error. Please try again.');
                }
            })
            .catch(error => {
                console.error('Error:', error);
                // Remove typing indicator
                const indicator = document.getElementById('typing-indicator');
                if (indicator) indicator.remove();
                
                addMessageToChat('ai', 'Sorry, I encountered an error. Please try again.');
            });
        }
        
        // Add message to chat UI
        function addMessageToChat(sender, message) {
            const messageDiv = document.createElement('div');
            messageDiv.className = `message ${sender}-message`;
            
            const contentDiv = document.createElement('div');
            contentDiv.className = 'message-content';

            if (sender === 'ai') {
                const formattedMessage = String(message).replace(/\r\n/g, '\n');
                const lines = formattedMessage.split('\n');

                lines.forEach((line) => {
                    const trimmed = line.trim();

                    if (!trimmed) {
                        contentDiv.appendChild(document.createElement('br'));
                        return;
                    }

                    const lineDiv = document.createElement('div');
                    const bulletMatch = trimmed.match(/^([•\-*])\s*(.+)$/);
                    const numberedMatch = trimmed.match(/^\d+[.)]\s*(.+)$/);

                    if (bulletMatch) {
                        lineDiv.className = 'chat-bullet';
                        lineDiv.appendChild(document.createTextNode('• '));
                        appendInlineMarkdown(lineDiv, bulletMatch[2]);
                    } else if (numberedMatch) {
                        lineDiv.className = 'chat-line chat-numbered';
                        appendInlineMarkdown(lineDiv, trimmed);
                    } else {
                        lineDiv.className = 'chat-line';
                        appendInlineMarkdown(lineDiv, trimmed);
                    }

                    contentDiv.appendChild(lineDiv);
                });
            } else {
                const messageP = document.createElement('p');
                messageP.textContent = message;
                contentDiv.appendChild(messageP);
            }

            messageDiv.appendChild(contentDiv);
            chatMessages.appendChild(messageDiv);
            
            scrollToBottom();
        }

        function appendInlineMarkdown(container, text) {
            const parts = String(text).split(/(\*\*[^*]+\*\*)/g);

            parts.forEach((part) => {
                if (/^\*\*[^*]+\*\*$/.test(part)) {
                    const strong = document.createElement('strong');
                    strong.textContent = part.slice(2, -2);
                    container.appendChild(strong);
                } else {
                    container.appendChild(document.createTextNode(part));
                }
            });
        }
        
        // Event listeners
        sendButton.addEventListener('click', sendMessage);
        
        userInput.addEventListener('keypress', function(e) {
            if (e.key === 'Enter') {
                sendMessage();
            }
        });
        
        // Check if URL has a question parameter
        const urlParams = new URLSearchParams(window.location.search);
        const question = urlParams.get('question');
        
        if (question) {
            let predefinedQuestion = '';
            
            switch(question) {
                case 'admission':
                    predefinedQuestion = 'Tell me about the admission process';
                    break;
                case 'courses':
                    predefinedQuestion = 'What courses do you offer?';
                    break;
                case 'fees':
                    predefinedQuestion = 'What is the fee structure?';
                    break;
                case 'scholarships':
                    predefinedQuestion = 'Do you offer scholarships?';
                    break;
            }
            
            if (predefinedQuestion) {
                userInput.value = predefinedQuestion;
                sendMessage();
            }
        }
    }

    const sectionPanels = document.querySelectorAll('.section-chat-panel');
    if (sectionPanels.length) {
        const storageKey = 'lnct_dashboard_section_chats';

        function escapeHtml(text) {
            return String(text)
                .replace(/&/g, '&amp;')
                .replace(/</g, '&lt;')
                .replace(/>/g, '&gt;')
                .replace(/\"/g, '&quot;')
                .replace(/'/g, '&#039;');
        }

        function getStoredChats() {
            try {
                const stored = localStorage.getItem(storageKey);
                return stored ? JSON.parse(stored) : {};
            } catch (error) {
                console.error('Failed to parse dashboard chats:', error);
                return {};
            }
        }

        function saveStoredChats(chats) {
            localStorage.setItem(storageKey, JSON.stringify(chats));
        }

        function renderSectionMessages(section) {
            const panel = document.querySelector(`.section-chat-panel[data-section="${section}"]`);
            if (!panel) return;

            const chatWindow = panel.querySelector('.chat-window');
            const chats = getStoredChats();
            const messages = chats[section] || [];

            if (!messages.length) {
                chatWindow.innerHTML = '<div class="empty-state">No chats yet for this section.</div>';
                return;
            }

            chatWindow.innerHTML = messages.map(msg => `
                <div class="chat-message ${msg.sender}-message">
                    <div class="chat-bubble">${escapeHtml(msg.message)}</div>
                </div>
            `).join('');
            chatWindow.scrollTop = chatWindow.scrollHeight;
        }

        function addSectionMessage(section, sender, message) {
            const chats = getStoredChats();
            chats[section] = chats[section] || [];
            chats[section].push({ sender, message });
            saveStoredChats(chats);
            renderSectionMessages(section);
        }

        function sendSectionMessage(section, inputElement) {
            const message = inputElement.value.trim();
            if (!message) return;

            addSectionMessage(section, 'user', message);
            inputElement.value = '';

            const panel = document.querySelector(`.section-chat-panel[data-section="${section}"]`);
            const chatWindow = panel.querySelector('.chat-window');
            const typingEl = document.createElement('div');
            typingEl.className = 'chat-message ai-message';
            typingEl.innerHTML = '<div class="chat-bubble">Thinking...</div>';
            chatWindow.appendChild(typingEl);
            chatWindow.scrollTop = chatWindow.scrollHeight;

            fetch('/send_message', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ message: message })
            })
            .then(response => response.json())
            .then(data => {
                const text = data.status === 'success' ? data.response : 'Sorry, I encountered an error. Please try again.';
                addSectionMessage(section, 'ai', text);
            })
            .catch(() => {
                addSectionMessage(section, 'ai', 'Sorry, I encountered an error. Please try again.');
            });
        }

        sectionPanels.forEach(panel => {
            const section = panel.dataset.section;
            const input = panel.querySelector('.section-input');
            const sendButton = panel.querySelector('.send-section-btn');
            const clearButton = panel.querySelector('.clear-section-btn');

            renderSectionMessages(section);

            sendButton.addEventListener('click', () => sendSectionMessage(section, input));
            input.addEventListener('keypress', function(event) {
                if (event.key === 'Enter') {
                    sendSectionMessage(section, input);
                }
            });

            clearButton.addEventListener('click', () => {
                const chats = getStoredChats();
                chats[section] = [];
                saveStoredChats(chats);
                renderSectionMessages(section);
            });
        });

        document.querySelectorAll('.action-card').forEach(card => {
            card.addEventListener('click', function() {
                const questionType = this.getAttribute('data-question');
                const panel = document.querySelector(`.section-chat-panel[data-section="${questionType}"]`);
                const input = panel ? panel.querySelector('.section-input') : null;
                const questionMap = {
                    admission: 'Tell me about the admission process',
                    courses: 'What courses do you offer?',
                    fees: 'What is the fee structure?',
                    scholarships: 'Do you offer scholarships?'
                };

                if (panel && input) {
                    input.value = questionMap[questionType] || '';
                    panel.scrollIntoView({ behavior: 'smooth', block: 'start' });
                    input.focus();
                }
            });
        });

        const clearAllChatsBtn = document.getElementById('clearAllChatsBtn');
        if (clearAllChatsBtn) {
            clearAllChatsBtn.addEventListener('click', function() {
                if (confirm('Are you sure you want to clear all chats?')) {
                    sectionPanels.forEach(panel => {
                        const section = panel.dataset.section;
                        const chats = getStoredChats();
                        chats[section] = [];
                        saveStoredChats(chats);
                        renderSectionMessages(section);
                    });

                    fetch('/clear_chat_history', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' }
                    });
                }
            });
        }
    }
    
    // Admin functionality
    if (addFaqForm) {
        addFaqForm.addEventListener('submit', function(e) {
            e.preventDefault();
            
            const question = document.getElementById('newQuestion').value;
            const answer = document.getElementById('newAnswer').value;
            
            fetch('/admin/add_query', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ question: question, answer: answer })
            })
            .then(response => response.json())
            .then(data => {
                if (data.status === 'success') {
                    alert('FAQ added successfully!');
                    window.location.reload();
                } else {
                    alert('Error adding FAQ: ' + data.message);
                }
            })
            .catch(error => {
                console.error('Error:', error);
                alert('Error adding FAQ. Please try again.');
            });
        });
    }
    
    // Modal functionality
    if (closeModal) {
        closeModal.addEventListener('click', function() {
            editModal.style.display = 'none';
        });
        
        window.addEventListener('click', function(event) {
            if (event.target === editModal) {
                editModal.style.display = 'none';
            }
        });
    }
    
    if (editFaqForm) {
        editFaqForm.addEventListener('submit', function(e) {
            e.preventDefault();
            
            const id = document.getElementById('editId').value;
            const question = document.getElementById('editQuestion').value;
            const answer = document.getElementById('editAnswer').value;
            
            fetch(`/admin/update_query/${id}`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ question: question, answer: answer })
            })
            .then(response => response.json())
            .then(data => {
                if (data.status === 'success') {
                    alert('FAQ updated successfully!');
                    window.location.reload();
                } else {
                    alert('Error updating FAQ: ' + data.message);
                }
            })
            .catch(error => {
                console.error('Error:', error);
                alert('Error updating FAQ. Please try again.');
            });
        });
    }
});

// Global functions for admin operations
function editFaq(id, question, answer) {
    document.getElementById('editId').value = id;
    document.getElementById('editQuestion').value = question;
    document.getElementById('editAnswer').value = answer;
    document.getElementById('editModal').style.display = 'block';
}

function deleteFaq(id) {
    if (confirm('Are you sure you want to delete this FAQ?')) {
        fetch(`/admin/delete_query/${id}`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            }
        })
        .then(response => response.json())
        .then(data => {
            if (data.status === 'success') {
                alert('FAQ deleted successfully!');
                window.location.reload();
            } else {
                alert('Error deleting FAQ: ' + data.message);
            }
        })
        .catch(error => {
            console.error('Error:', error);
            alert('Error deleting FAQ. Please try again.');
        });
    }
}

function addCampusGallery(media) {
    const messageDiv = document.createElement('div');
    messageDiv.className = 'message ai-message campus-gallery-message';

    const contentDiv = document.createElement('div');
    contentDiv.className = 'message-content campus-gallery';

    const grid = document.createElement('div');
    grid.className = 'campus-gallery-grid';

    media.items.forEach((item) => {
        const card = document.createElement('a');
        card.className = 'campus-gallery-card';
        card.href = item.url;
        card.target = '_blank';
        card.rel = 'noopener noreferrer';

        const image = document.createElement('img');
        image.src = item.url;
        image.alt = item.title;
        image.loading = 'lazy';
        image.addEventListener('error', () => {
            card.href = 'https://lnct.ac.in/';
            image.style.display = 'none';
        });

        const title = document.createElement('span');
        title.textContent = item.title;

        card.appendChild(image);
        card.appendChild(title);
        grid.appendChild(card);
    });

    contentDiv.appendChild(grid);

    if (media.instagram_url) {
        const instagramLink = document.createElement('a');
        instagramLink.className = 'campus-tour-link instagram-profile-link';
        instagramLink.href = media.instagram_url;
        instagramLink.target = '_blank';
        instagramLink.rel = 'noopener noreferrer';
        instagramLink.textContent = 'Open ' + media.instagram_id + ' on Instagram';
        contentDiv.appendChild(instagramLink);

        const note = document.createElement('div');
        note.className = 'chat-line';
        note.textContent = 'Latest posts are loaded by Instagram and may require login.';
        contentDiv.appendChild(note);
    }

    if (media.tour_url) {
        const tourLink = document.createElement('a');
        tourLink.className = 'campus-tour-link';
        tourLink.href = media.tour_url;
        tourLink.target = '_blank';
        tourLink.rel = 'noopener noreferrer';
        tourLink.textContent = 'Open LNCT 360° Virtual Tour';
        contentDiv.appendChild(tourLink);
    }

    messageDiv.appendChild(contentDiv);
    chatMessages.appendChild(messageDiv);
    chatMessages.scrollTop = chatMessages.scrollHeight;
}
