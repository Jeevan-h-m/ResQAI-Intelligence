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
