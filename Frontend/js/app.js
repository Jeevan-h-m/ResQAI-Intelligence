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
  const topClockEl = document.getElementById('top-clock');
  const liveClockEl = document.getElementById('live-clock');
  const clockEl = topClockEl || liveClockEl;
  if (!clockEl) return;

  const isCompactLive = !topClockEl && Boolean(liveClockEl);
  let lastText = '';

  function update() {
    if (document.hidden) return;
    const now = new Date();
    let nextText;
    if (isCompactLive) {
      nextText = now.toISOString().slice(11, 19) + ' UTC';
    } else {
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
      nextText = `${formattedDate} | ${formattedTime} UTC`;
    }
    if (nextText !== lastText) {
      lastText = nextText;
      clockEl.textContent = nextText;
    }
  }

  update();
  const intervalId = setInterval(update, 1000);
  const onVisibilityChange = () => {
    if (!document.hidden) update();
  };
  document.addEventListener('visibilitychange', onVisibilityChange);
  window.addEventListener('pagehide', () => {
    clearInterval(intervalId);
    document.removeEventListener('visibilitychange', onVisibilityChange);
  }, { once: true });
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
            const response = await fetch('http://127.0.0.1:8000/api/v1/rag/landslide/ask', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ question: question })
            });

            const data = await response.json();
            
            chatBody.removeChild(loadingMsg);
            addMessage(data.answer, 'ai');

            // =========================================================
            // DIRECT MAP INTEGRATION 
            // =========================================================
            if (data.data && data.data.length > 0) {
                const map = window.permanentMap || mapInstance;
                
                if (map) {
                    console.log("Map found! Plotting points...");

                    const btnLandslide = document.getElementById('btn-mode-landslide');
                    const btnEarthquake = document.getElementById('btn-mode-earthquake');
                    if (btnLandslide) btnLandslide.classList.add('active');
                    if (btnEarthquake) btnEarthquake.classList.remove('active');

                    if (window.earthquakeLayer) map.removeLayer(window.earthquakeLayer);
                    if (window.chatbotLandslideLayer) map.removeLayer(window.chatbotLandslideLayer);
                    
                    window.chatbotLandslideLayer = L.layerGroup().addTo(map);
                    const bounds = [];

                    data.data.forEach(landslide => {
                        const lat = parseFloat(landslide.latitude);
                        const lng = parseFloat(landslide.longitude);

                        if (isNaN(lat) || isNaN(lng) || lat === 0 || lng === 0) {
                            return;
                        }

                        const marker = L.circleMarker([lat, lng], {
                            radius: 10,
                            fillColor: "#ef4444",
                            color: "#ffffff",
                            weight: 2,
                            opacity: 1,
                            fillOpacity: 1
                        });

                        marker.bindPopup(`
                            <div style="font-family: sans-serif;">
                                <h4 style="margin: 0 0 5px 0; color: #ef4444;">⚠️ AI Found Landslide</h4>
                                <b>District:</b> ${landslide.district || 'Unknown'}<br>
                                <b>Volume:</b> ${landslide.volume_cum || 0} m³
                            </div>
                        `);
                        
                        marker.addTo(window.chatbotLandslideLayer);
                        bounds.push([lat, lng]);
                    });

                    if (bounds.length > 0) {
                        map.fitBounds(bounds, { padding: [50, 50], maxZoom: 12 });
                        console.log("Map flew to bounds successfully!");
                    }
                } else {
                    console.error("Map variable not found. Is window.permanentMap defined in map.js?");
                    addMessage("⚠️ Data found, but the map is not loaded on this page.", 'ai');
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


// ================= DRAGGABLE DORAEMON LOGIC =================
document.addEventListener('DOMContentLoaded', () => {
    const chatbotContainer = document.getElementById('chatbot-container');
    const chatToggleBtn = document.getElementById('chat-toggle-btn');

    if (!chatbotContainer || !chatToggleBtn) return;

    let isDragging = false;
    let hasMoved = false;
    let startX, startY, initialLeft, initialTop;

    chatbotContainer.addEventListener('mousedown', (e) => {
        if (e.target.tagName.toLowerCase() === 'input') return;
        isDragging = true;
        hasMoved = false;
        const rect = chatbotContainer.getBoundingClientRect();
        chatbotContainer.style.right = 'auto';
        chatbotContainer.style.bottom = 'auto';
        chatbotContainer.style.left = rect.left + 'px';
        chatbotContainer.style.top = rect.top + 'px';
        startX = e.clientX;
        startY = e.clientY;
        initialLeft = rect.left;
        initialTop = rect.top;
        chatbotContainer.style.animation = 'none'; 
    });

    document.addEventListener('mousemove', (e) => {
        if (!isDragging) return;
        hasMoved = true;
        const dx = e.clientX - startX;
        const dy = e.clientY - startY;
        chatbotContainer.style.left = `${initialLeft + dx}px`;
        chatbotContainer.style.top = `${initialTop + dy}px`;
    });

    document.addEventListener('mouseup', () => {
        if (isDragging) {
            isDragging = false;
            chatbotContainer.style.animation = 'floatBubble 2s ease-in-out infinite';
        }
    });

    chatToggleBtn.addEventListener('click', (e) => {
        if (hasMoved) {
            e.preventDefault();
            return;
        }
    });
});