document.addEventListener('DOMContentLoaded', () => {
    console.log('L-Chain Blockchain Interface Initialized.');

    // Add scroll effect to navbar
    const nav = document.querySelector('nav');
    window.addEventListener('scroll', () => {
        if (window.scrollY > 50) {
            nav.style.boxShadow = '0 10px 30px rgba(0,0,0,0.3)';
        } else {
            nav.style.boxShadow = 'none';
        }
    });

    // Simple toast or notification system could be added here
});
