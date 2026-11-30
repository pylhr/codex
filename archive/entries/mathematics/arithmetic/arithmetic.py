from manim import *


class EnhancedArithmeticWithVisuals(Scene):
    def construct(self):
        # Title
        title = Text("Basic Arithmetic Operations", font_size=48).to_edge(UP)
        self.play(FadeIn(title))
        self.play(FadeOut(title))

        # Addition
        addition_text = MathTex("5 + 3 = 8", font_size=48).to_edge(UP)
        self.play(Write(addition_text))
        self.wait(1)

        # Visualizing addition on a number line
        number_line = NumberLine(x_range=[0, 10, 1], length=10, include_numbers=True)
        number_line.shift(DOWN)
        self.play(Create(number_line))
        self.wait(1)

        dot_5 = Dot(number_line.n2p(5), color=YELLOW)
        dot_3 = Dot(number_line.n2p(3), color=BLUE)
        dot_8 = Dot(number_line.n2p(8), color=GREEN)
        self.play(FadeIn(dot_5), FadeIn(dot_3))
        self.wait(1)

        arrow = Arrow(
            start=dot_5.get_center(), end=dot_8.get_center(), buff=0, color=GREEN
        )
        self.play(GrowArrow(arrow))
        self.wait(1)

        self.play(FadeIn(dot_8))
        self.wait(1)

        # Clear previous visualizations
        self.play(FadeOut(dot_5, dot_3, dot_8, arrow, number_line, addition_text))

        # Subtraction
        subtraction_text = MathTex("10 - 4 = 6", font_size=48).to_edge(UP)
        self.play(Write(subtraction_text))
        self.wait(1)

        # Visualizing subtraction with groups of dots
        group_10 = VGroup(*[Dot(color=YELLOW) for _ in range(10)])
        group_10.arrange_in_grid(rows=1, buff=0.5)
        group_10.shift(UP)

        group_4 = VGroup(*[Dot(color=BLUE) for _ in range(4)])
        group_4.arrange_in_grid(rows=1, buff=0.5)
        group_4.next_to(group_10, DOWN, buff=0.5)

        self.play(FadeIn(group_10))
        self.wait(1)
        self.play(FadeOut(group_4))
        self.wait(1)

        remaining_6 = VGroup(*[Dot(color=GREEN) for _ in range(6)])
        remaining_6.arrange_in_grid(rows=1, buff=0.5)
        remaining_6.shift(DOWN)

        self.play(FadeIn(remaining_6))
        self.wait(1)

        # Clear previous visualizations
        self.play(FadeOut(group_10, remaining_6, subtraction_text))

        # Multiplication
        multiplication_text = MathTex("2 \\times 7 = 14", font_size=48).to_edge(UP)
        self.play(Write(multiplication_text))
        self.wait(1)

        # Visualizing multiplication with an array of dots
        array = VGroup(*[Dot(color=YELLOW) for _ in range(14)])
        array.arrange_in_grid(rows=2, buff=0.5)
        self.play(FadeIn(array))
        self.wait(1)

        # Clear previous visualizations
        self.play(FadeOut(array, multiplication_text))

        # Division
        division_text = MathTex("16 \\div 2 = 8", font_size=48).to_edge(UP)
        self.play(Write(division_text))
        self.wait(1)

        # Visualizing division with an array of dots
        group_16 = VGroup(*[Dot(color=YELLOW) for _ in range(16)])
        group_16.arrange_in_grid(rows=2, buff=0.5)
        self.play(FadeIn(group_16))
        self.wait(1)

        # Divide the group into two equal parts
        group_8_1 = VGroup(*group_16[:8])
        group_8_2 = VGroup(*group_16[8:])
        group_8_1.shift(LEFT)
        group_8_2.shift(RIGHT)

        self.play(group_8_1.animate.shift(LEFT * 2), group_8_2.animate.shift(RIGHT * 2))
        self.wait(1)

        # Clear previous visualizations
        self.play(FadeOut(group_8_1, group_8_2, division_text))

        self.wait(2)
