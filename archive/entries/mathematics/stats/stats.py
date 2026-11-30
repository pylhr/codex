from manim import *


class BasicStatistics(Scene):
    def construct(self):
        # Title
        title = Text(
            "Basic Statistics: Mean, Median, Mode, and Standard Deviation", font_size=36
        ).to_edge(UP)
        self.play(FadeIn(title))

        # Sample dataset
        data_points = [1, 2, 2, 3, 4, 7, 9]
        data_labels = [str(i) for i in data_points]

        # Axes
        axes = Axes(
            x_range=[0, 10, 1],
            y_range=[0, 1, 1],
            x_length=10,
            y_length=2,
            axis_config={"color": BLUE},
            tips=False,
        ).shift(DOWN)

        x_labels = axes.get_x_axis().get_number_mobjects(data_points)
        x_labels_text = [Tex(f"{i}") for i in data_points]
        for i, label in enumerate(x_labels_text):
            label.next_to(x_labels[i], DOWN)

        self.play(Create(axes), *[Write(label) for label in x_labels_text])

        # Data points on the x-axis
        dots = VGroup(
            *[Dot(axes.coords_to_point(x, 0), color=YELLOW) for x in data_points]
        )
        self.play(FadeIn(dots))

        # Mean
        mean_value = sum(data_points) / len(data_points)
        mean_line = DashedLine(
            start=axes.c2p(mean_value, 0), end=axes.c2p(mean_value, 1), color=GREEN
        )
        mean_label = Tex(f"Mean = {mean_value:.2f}", color=GREEN).next_to(mean_line, UP)

        self.play(Create(mean_line), Write(mean_label))
        self.wait(1)

        # Median
        sorted_data = sorted(data_points)
        median_value = sorted_data[len(sorted_data) // 2]
        median_line = DashedLine(
            start=axes.c2p(median_value, 0), end=axes.c2p(median_value, 1), color=BLUE
        )
        median_label = Tex(f"Median = {median_value}", color=BLUE).next_to(
            median_line, UP
        )

        self.play(Create(median_line), Write(median_label))
        self.wait(1)

        # Mode
        mode_value = max(set(data_points), key=data_points.count)
        mode_line = DashedLine(
            start=axes.c2p(mode_value, 0), end=axes.c2p(mode_value, 1), color=RED
        )
        mode_label = Tex(f"Mode = {mode_value}", color=RED).next_to(mode_line, UP)

        self.play(Create(mode_line), Write(mode_label))
        self.wait(1)

        # Standard deviation
        def calculate_standard_deviation(data):
            mean = sum(data) / len(data)
            variance = sum((x - mean) ** 2 for x in data) / len(data)
            return variance**0.5

        stddev_value = calculate_standard_deviation(data_points)
        stddev_label = Tex(
            f"Standard Deviation = {stddev_value:.2f}", color=PURPLE
        ).next_to(mean_label, DOWN, buff=1)

        self.play(Write(stddev_label))
        self.wait(1)

        # Final pause and fade out
        self.play(
            FadeOut(
                mean_line,
                mean_label,
                median_line,
                median_label,
                mode_line,
                mode_label,
                stddev_label,
                title,
                axes,
                dots,
                *x_labels_text,
            )
        )

        self.wait(2)
