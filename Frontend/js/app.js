/* ==========================================================================
   ResQAI - Core Application Framework & Global Handlers
   ========================================================================== */

document.addEventListener('DOMContentLoaded', () => {
  initLiveClock();
  initSidebarNavigation();
  initMobileMenuToggle();
});

// Live Date & Time Updater in Top Bar
function initLiveClock() {
  const clockEl = document.getElementById('top-clock');
  if (!clockEl) return;

  function update() {
    const now = new Date();
    const formattedDate = now.toLocaleDateString('en-US', {
      weekday: 'short',
      month: 'short',
      day: 'numeric',
      year: 'numeric'
    });
    const formattedTime = now.toLocaleTimeString('en-US', {
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
      hour12: true
    });
    clockEl.textContent = `${formattedDate} | ${formattedTime} UTC`;
  }

  update();
  setInterval(update, 1000);
}

// Sidebar Active Navigation Link Setter
function initSidebarNavigation() {
  const currentPath = window.location.pathname.split('/').pop() || 'index.html';
  const navLinks = document.querySelectorAll('.sidebar-menu .menu-item');

  navLinks.forEach(link => {
    const href = link.getAttribute('href');
    if (href === currentPath || (currentPath === '' && href === 'index.html')) {
      link.classList.add('active');
    } else {
      link.classList.remove('active');
    }
  });
}

// Mobile Menu Drawer Toggle
function initMobileMenuToggle() {
  const toggleBtn = document.getElementById('mobile-toggle');
  const sidebar = document.querySelector('.sidebar');

  if (toggleBtn && sidebar) {
    toggleBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      sidebar.classList.toggle('open');
    });

    document.addEventListener('click', (e) => {
      if (!sidebar.contains(e.target) && !toggleBtn.contains(e.target)) {
        sidebar.classList.remove('open');
      }
    });
  }
}



// ================= RESQAI CHATBOT LOGIC =================
document.addEventListener('DOMContentLoaded', () => {
    const chatToggleBtn = document.getElementById('chat-toggle-btn');
    const chatWindow = document.getElementById('chat-window');
    const closeChatBtn = document.getElementById('close-chat');
    const sendBtn = document.getElementById('send-btn');
    const chatInput = document.getElementById('chat-input');
    const chatBody = document.getElementById('chat-body');

    // Only run if the chatbot HTML exists on the page
    if (!chatToggleBtn) return;

    // Toggle Chat Window
    chatToggleBtn.addEventListener('click', () => chatWindow.classList.remove('hidden'));
    closeChatBtn.addEventListener('click', () => chatWindow.classList.add('hidden'));

    // Function to add messages to UI
    function addMessage(text, sender) {
        const msgDiv = document.createElement('div');
        msgDiv.className = `message ${sender === 'user' ? 'user-message' : 'ai-message'}`;
        msgDiv.textContent = text;
        chatBody.appendChild(msgDiv);
        chatBody.scrollTop = chatBody.scrollHeight;
    }

    // Send Message to Backend
    async function sendChatMessage() {
        const question = chatInput.value.trim();
        if (!question) return;

        addMessage(question, 'user');
        chatInput.value = '';
        
        addMessage("Thinking...", 'ai');
        const loadingMsg = chatBody.lastChild;

        try {
            // Call your FastAPI RAG endpoint
            const response = await fetch('http://127.0.0.1:8000/api/v1/rag/landslide/ask', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ question: question })
            });

            const data = await response.json();
            
            chatBody.removeChild(loadingMsg);
            addMessage(data.answer, 'ai');

            // BONUS: Plot the returned data on the map!
            if (data.data && data.data.length > 0) {
                // If your map object is globally available, you can call a function to clear and plot
                if (typeof focusMapOnLandslides === 'function') {
                    focusMapOnLandslides(data.data);
                }
            }

        } catch (error) {
            chatBody.removeChild(loadingMsg);
            addMessage("Sorry, I am having trouble connecting to the server.", 'ai');
            console.error(error);
        }
    }

    sendBtn.addEventListener('click', sendChatMessage);
    chatInput.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') sendChatMessage();
    });
});
// ========================================================



// ================= DRAGGABLE DORAEMON LOGIC =================
document.addEventListener('DOMContentLoaded', () => {
    const chatbotContainer = document.getElementById('chatbot-container');
    const chatToggleBtn = document.getElementById('chat-toggle-btn');

    if (!chatbotContainer || !chatToggleBtn) return;

    let isDragging = false;
    let hasMoved = false;
    let startX, startY, initialLeft, initialTop;

    // When mouse goes down on Doraemon
    chatbotContainer.addEventListener('mousedown', (e) => {
        // Don't drag if they are clicking the chat input
        if (e.target.tagName.toLowerCase() === 'input') return;

        isDragging = true;
        hasMoved = false;
        
        // Get current position
        const rect = chatbotContainer.getBoundingClientRect();
        
        // Change to absolute positioning based on current screen location
        chatbotContainer.style.right = 'auto';
        chatbotContainer.style.bottom = 'auto';
        chatbotContainer.style.left = rect.left + 'px';
        chatbotContainer.style.top = rect.top + 'px';

        startX = e.clientX;
        startY = e.clientY;
        initialLeft = rect.left;
        initialTop = rect.top;
        
        chatbotContainer.style.animation = 'none'; // Stop the floating bubble animation while dragging
    });

    // When mouse moves
    document.addEventListener('mousemove', (e) => {
        if (!isDragging) return;
        
        hasMoved = true;
        const dx = e.clientX - startX;
        const dy = e.clientY - startY;

        chatbotContainer.style.left = `${initialLeft + dx}px`;
        chatbotContainer.style.top = `${initialTop + dy}px`;
    });

    // When mouse is released
    document.addEventListener('mouseup', () => {
        if (isDragging) {
            isDragging = false;
            // Restart float animation
            chatbotContainer.style.animation = 'floatBubble 2s ease-in-out infinite';
        }
    });

    // Handle Click (Open chat) - Only if they didn't drag it
    chatToggleBtn.addEventListener('click', (e) => {
        if (hasMoved) {
            e.preventDefault();
            return; // Don't open chat if they were just dragging
        }
        // The open chat logic is already in your previous JS, 
        // so this click will just bubble up to it.
    });
});