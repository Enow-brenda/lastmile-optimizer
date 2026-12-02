// Demo login – store role in localStorage and navigate to the appropriate dashboard
document.getElementById('driverBtn').addEventListener('click', function() {
  localStorage.setItem('demoRole', 'driver');
  // In a real app, you might fetch a driver record from the API first
  // e.g., fetch('/api/driver-demo').then(r => r.json()).then(data => { /* store driver data */ });
  window.location.href = 'driver-dashboard.html';
});

document.getElementById('opsBtn').addEventListener('click', function() {
  localStorage.setItem('demoRole', 'operations');
  // Optionally fetch ops summary, but for this demo just navigate
  window.location.href = 'operations-dashboard.html';
});

// Optional: on page load, check for a stored role and redirect automatically
document.addEventListener('DOMContentLoaded', function() {
  const storedRole = localStorage.getItem('demoRole');
  if (storedRole === 'driver') {
    window.location.href = 'driver-dashboard.html';
  } else if (storedRole === 'operations') {
    window.location.href = 'operations-dashboard.html';
  }
});