"""
Long-form copy that more than one part of the site needs.

The About copy appears in the About section and is also given to the portfolio
assistant, so it lives here once instead of in two places that could drift
apart. Keep it under 200 words in total.
"""

# One frame per column in the About section: its word, picture and text.
ABOUT_FRAMES = (
    {
        "title": "Now",
        "image": "img/about-now.webp",
        "text": (
            "I’m an AI Engineer Intern at Reward360 in Bengaluru, and a B.Tech Computer "
            "Science graduate from the College of Engineering Muttathara, "
            "class of 2026. I work mainly in Python: preparing data, training "
            "models and writing the backends around them. I like taking a "
            "large, vague idea and breaking it into small pieces of clean code."
        ),
    },
    {
        "title": "Built",
        "image": "img/about-built.webp",
        "text": (
            "My blood smear classifier, built with TensorFlow, Keras and "
            "OpenCV, sorts images into four categories. Gilto answers "
            "questions from your own documents and cites its sources. With a "
            "team of four, I streamed live ESP32 sensor data through Firebase "
            "for AI-based learning disability detection. Bilbo is a "
            "full-stack task manager in React and Express."
        ),
    },
    {
        "title": "Next",
        "image": "img/about-next.webp",
        "text": (
            "First, I want to learn how software runs in real production and "
            "get very good at writing clean code that scales. After that "
            "comes system design. In the long run I want to be a technical "
            "architect, deciding how a whole system fits together and not "
            "only the model inside it."
        ),
    },
)

ABOUT_PARAGRAPHS = tuple(frame["text"] for frame in ABOUT_FRAMES)
