"""One frame of vertical motion with gravity and a bouncing floor."""


def prepare(speed, dt):
    return speed - 9.81 * dt


def step(height, speed, dt):
    return height + speed * dt


def finish(height, speed):
    if height < 0:
        return -height, abs(speed) * 0.85
    return height, speed


def run(height, speed, dt):
    new_speed = prepare(speed, dt)
    new_height = step(height, new_speed, dt)
    return finish(new_height, new_speed)
