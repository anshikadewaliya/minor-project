document.addEventListener('DOMContentLoaded', function() {
    // Chat functionality
    const chatMessages = document.getElementById('chatMessages');
    const userInput = document.getElementById('userInput');
    const sendButton = document.getElementById('sendButton');
    const uploadButton = document.getElementById('uploadButton');
    const documentUpload = document.getElementById('documentUpload');
    const deleteChatHistoryButton = document.getElementById('deleteChatHistoryBtn');
    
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

        if (deleteChatHistoryButton) {
            deleteChatHistoryButton.addEventListener('click', function() {
                if (!confirm('Delete your entire chat history? This cannot be undone.')) return;

                fetch('/clear_chat_history', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' }
                })
                .then(async response => {
                    const data = await response.json().catch(() => ({}));
                    if (!response.ok) {
                        throw new Error(data.message || 'Your chat history could not be deleted.');
                    }
                    return data;
                })
                .then(() => {
                    try {
                        localStorage.removeItem(
                            'lnct_dashboard_section_chats_' + chatMessages.dataset.chatScope
                        );
                    } catch (error) {
                        console.error('Could not clear the local chat cache:', error);
                    }

                    chatMessages.innerHTML =
                        '<div class="empty-chat-state"><i class="fas fa-comments"></i>' +
                        '<p>No messages yet. Ask a question to start your conversation.</p></div>';
                })
                .catch(error => {
                    addMessageToChat('ai', error.message || 'Your chat history could not be deleted.');
                });
            });
        }
        
        // Send message function
        function sendMessage() {
            const message = userInput.value.trim();
            if (message === '') {
                addMessageToChat('ai', 'Please enter a question before sending.');
                userInput.focus();
                return;
            }

            if (!navigator.onLine) {
                addMessageToChat('ai', 'You appear to be offline. Please check your internet connection and try again.');
                return;
            }
            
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
            .then(async response => {
                const data = await response.json().catch(() => ({}));
                if (!response.ok) {
                    throw new Error(data.message || 'The chatbot could not process your request.');
                }
                return data;
            })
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
                    addMessageToChat('ai', data.message || 'Sorry, I encountered an error. Please try again.');
                }
            })
            .catch(error => {
                console.error('Error:', error);
                // Remove typing indicator
                const indicator = document.getElementById('typing-indicator');
                if (indicator) indicator.remove();
                
                const fallback = navigator.onLine
                    ? 'The chatbot service could not be reached. Please try again in a moment.'
                    : 'You appear to be offline. Please check your internet connection and try again.';
                addMessageToChat('ai', error.message && error.message !== 'Failed to fetch' ? error.message : fallback);
            });
        }
        
        // Add message to chat UI
        function getOutputKind(message) {
            const text = String(message).toLowerCase();
            if (/offline|temporarily unavailable|could not be reached|technical difficulties|unable to connect|not configured|timed out|not authenticated|rate limit|quota/.test(text)) {
                return 'fallback-output';
            }
            if (/please enter|please log in|unsupported document|could not be uploaded|could not be processed|invalid request|encountered an error/.test(text)) {
                return 'error-output';
            }
            if (/uploaded successfully|processed successfully/.test(text)) {
                return 'success-output';
            }
            return '';
        }

        function addMessageToChat(sender, message) {
            const messageDiv = document.createElement('div');
            const outputKind = sender === 'ai' ? getOutputKind(message) : '';
            messageDiv.className = `message ${sender}-message ${outputKind}`;
            
            const contentDiv = document.createElement('div');
            contentDiv.className = 'message-content';

            if (sender === 'ai') {
                if (outputKind === 'fallback-output') {
                    const label = document.createElement('span');
                    label.className = 'chat-status-label';
                    label.textContent = 'Fallback response';
                    contentDiv.appendChild(label);
                } else if (outputKind === 'error-output') {
                    const label = document.createElement('span');
                    label.className = 'chat-status-label';
                    label.textContent = 'Error';
                    contentDiv.appendChild(label);
                } else if (outputKind === 'success-output') {
                    const label = document.createElement('span');
                    label.className = 'chat-status-label';
                    label.textContent = 'Document status';
                    contentDiv.appendChild(label);
                }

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

        if (uploadButton && documentUpload) {
            uploadButton.addEventListener('click', function() {
                documentUpload.click();
            });

            documentUpload.addEventListener('change', function() {
                if (!documentUpload.files.length) return;

                if (!navigator.onLine) {
                    addMessageToChat('ai', 'You appear to be offline. Please check your internet connection before uploading.');
                    documentUpload.value = '';
                    return;
                }

                const formData = new FormData();
                formData.append('document', documentUpload.files[0]);

                const processingIndicator = document.createElement('div');
                processingIndicator.className = 'message ai-message';
                processingIndicator.id = 'document-processing-indicator';
                processingIndicator.innerHTML =
                    '<div class="message-content document-processing-status">' +
                    '<i class="fas fa-spinner fa-spin"></i> Processing document...' +
                    '</div>';
                chatMessages.appendChild(processingIndicator);
                chatMessages.scrollTop = chatMessages.scrollHeight;

                fetch('/upload_document', {
                    method: 'POST',
                    body: formData
                })
                .then(async response => {
                    const data = await response.json().catch(() => ({}));
                    if (!response.ok) throw new Error(data.message || 'The document could not be uploaded.');
                    return data;
                })
                .then(data => {
                    const processingIndicator = document.getElementById('document-processing-indicator');
                    if (processingIndicator) processingIndicator.remove();
                    addMessageToChat('ai', `Document "${data.filename}" was uploaded successfully.`);
                })
                .catch(error => {
                    const processingIndicator = document.getElementById('document-processing-indicator');
                    if (processingIndicator) processingIndicator.remove();
                    addMessageToChat('ai', error.message || 'The document could not be uploaded.');
                })
                .finally(() => {
                    documentUpload.value = '';
                });
            });
        }
        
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
        const chatScope = document.querySelector('.dashboard-container').dataset.chatScope;
        const storageKey = 'lnct_dashboard_section_chats_' + chatScope;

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
            if (!message) {
                addSectionMessage(section, 'ai', 'Please enter a question before sending.');
                inputElement.focus();
                return;
            }

            if (!navigator.onLine) {
                addSectionMessage(section, 'ai', 'You appear to be offline. Please check your internet connection and try again.');
                return;
            }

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
            .then(async response => {
                const data = await response.json().catch(() => ({}));
                if (!response.ok) {
                    throw new Error(data.message || 'The chatbot could not process your request.');
                }
                return data;
            })
            .then(data => {
                const text = data.status === 'success'
                    ? data.response
                    : (data.message || 'Sorry, I encountered an error. Please try again.');
                addSectionMessage(section, 'ai', text);
            })
            .catch(error => {
                const fallback = navigator.onLine
                    ? 'The chatbot service could not be reached. Please try again in a moment.'
                    : 'You appear to be offline. Please check your internet connection and try again.';
                addSectionMessage(section, 'ai', error.message || fallback);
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
                if (!confirm('Delete all of your chat history? This cannot be undone.')) return;

                fetch('/clear_chat_history', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' }
                })
                .then(async response => {
                    const data = await response.json().catch(() => ({}));
                    if (!response.ok) {
                        throw new Error(data.message || 'Your chat history could not be deleted.');
                    }
                })
                .then(() => {
                    localStorage.removeItem(storageKey);
                    sectionPanels.forEach(panel => renderSectionMessages(panel.dataset.section));
                })
                .catch(error => {
                    alert(error.message || 'Your chat history could not be deleted.');
                });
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
