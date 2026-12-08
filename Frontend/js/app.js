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
