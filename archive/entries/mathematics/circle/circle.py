from manim import *


class CreateCircle(Scene):
    def construct(self):
        circle = Circle()  # create a circle
        circle.set_fill(PINK, opacity=0.5)  # set the color and transparency
        self.wait(1)
        self.play(Create(circle))  # show the circle on screen
        self.wait(2)  # wait for 2 seconds
