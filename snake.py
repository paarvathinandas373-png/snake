import turtle
import time
import random
delay = 0.1

score = 0
high_score = 0

wd = turtle.Screen()
wd.title("Snake Game")
wd.bgcolor("black")
wd.setup(width=600, height=600)
wd.tracer(0)

head = turtle.Turtle()
head.speed(0)
head.shape("square")
head.color("yellow")
head.penup()
head.goto(0,0)
head.direction = "stop"

food = turtle.Turtle()
food.speed(0)
food.shape("circle")
food.color("red")
food.penup()
food.goto(0,100)

segment = []

pen = turtle.Turtle()
pen.speed(0)
pen.shape("square")
pen.color("white")
pen.penup()
pen.hideturtle()
pen.goto(0,260)
pen.write("score:0  High Score: 0", align = "center",font=("Courier",24,"normal"))

def go_up():
    if head.direction != "down":
        head.direction = "up"
def go_down():
    if head.direction != "up":
        head.direction = "down"
def go_right():
    if head.direction != "left":
        head.direction = "right" 
def go_left():
    if head.direction != "right":
        head.direction = "left"           

def move():
    if head.direction == "up":
        y = head.ycor()
        head.sety(y + 20)
        time.sleep(delay)
    if head.direction == "down":
            y = head.ycor()
            head.sety(y - 20)
            time.sleep(delay) 
    if head.direction == "left":
            x = head.xcor()
            head.setx(x - 20)
            time.sleep(delay)
    if head.direction == "right":
            x = head.xcor()
            head.setx(x + 20)
            time.sleep(delay)                   

wd.listen()
wd.onkeypress(go_up,"w")
wd.onkeypress(go_down,"s")
wd.onkeypress(go_left,"a")
wd.onkeypress(go_right,"d")

while True:
    wd.update()
    
    if head.xcor()>290 or head.xcor()<-290 or head.ycor()>290 or head.ycor()<-290:
        time.sleep(1)
        head.goto(0,0)
        head.direction = "stop"
        
        for seg in segment:
            seg.goto(1000,1000)
        segment.clear()
        
        score = 0
        delay = 0.1
        pen.clear()    
        pen.write(f"Score: {score} High Score: {high_score}",align = "center", font = ("Courier",24,"normal")) 
        
    if head.distance(food)<20:
        x = random.randint(-290,290)
        y = random.randint(-290,290)
        food.goto(x,y)
        
        new_segment = turtle.Turtle()
        new_segment.speed(0)
        new_segment.shape("square")
        new_segment.color("grey")
        new_segment.penup()
        segment.append(new_segment)
        delay -= 0.001
        score += 10
        
        if score> high_score:
            high_score=score
        pen.clear()    
        pen.write(f"Score: {score} High Score: {high_score}",align = "center", font = ("Courier",24,"normal"))    
    
    for index in range(len(segment)-1,0,-1):
        x = segment[index-1].xcor()
        y = segment[index-1].ycor()
        segment[index].goto(x,y)
    if len(segment)>0:
        x = head.xcor()
        y = head.ycor()
        segment[0].goto(x,y)
        
    move()
    
    for seg in segment:
        if seg.distance(head)<20:
            time.sleep(1)
            head.goto(0,0)
            head.direction = "stop"
            for seg in segment:
                segment.goto(1000,1000)
            segment.clear()   
            score = 0
            delay =0.1
            pen.clear()    
            pen.write(f"Score: {score} High Score: {high_score}",align = "center", font = ("Courier",24,"normal")) 
wd.mainloop()