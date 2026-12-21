from manim import Scene, Rectangle, Square, BLUE, DOWN, UP, Create

class Lift(Scene):
    def construct(self):
        floor = Rectangle(width=5, height=0.1).shift(DOWN * 2)
        box = Square(side_length=0.7, color=BLUE).next_to(floor, UP, buff=0)
        self.play(Create(floor), Create(box))
        self.play(box.animate.shift(UP * 1.5), run_time=1.5)
        self.wait(0.5)
