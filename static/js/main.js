/**
 * main.js
 * Contains vanilla JS logic for the Ticket Booking App UI interactions.
 */

document.addEventListener('DOMContentLoaded', () => {

    // 1. Offers Banner Carousel Logic
    const slides = document.querySelectorAll('.carousel-slide');
    if (slides.length > 0) {
        let currentSlide = 0;

        // Function to switch slides
        const nextSlide = () => {
            // Remove active class from current slide
            slides[currentSlide].classList.remove('active');

            // Calculate next index
            currentSlide = (currentSlide + 1) % slides.length;

            // Add active class to new slide
            slides[currentSlide].classList.add('active');
        };

        // Rotate slides every 4 seconds
        setInterval(nextSlide, 4000);
    }

    // 2. Micro-interactions for buttons (ripple/glow effect simulation on click)
    const buttons = document.querySelectorAll('.btn');
    buttons.forEach(btn => {
        btn.addEventListener('mousedown', function () {
            this.style.transform = 'scale(0.95)';
        });

        btn.addEventListener('mouseup', function () {
            this.style.transform = 'scale(1)';
            this.style.transform = 'translateY(-2px)'; // Return to hover state
        });

        btn.addEventListener('mouseleave', function () {
            this.style.transform = '';
        });
    });

});
