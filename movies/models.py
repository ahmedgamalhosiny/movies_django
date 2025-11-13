# movies/models.py
from django.db import models
from django.contrib.auth.models import User


class Movie(models.Model):

    movie_id = models.IntegerField(unique=True)
    title = models.CharField(max_length=500)
    genres = models.CharField(max_length=500)  
    
    def __str__(self):
        return self.title
    
    class Meta:
        ordering = ['movie_id']


class Link(models.Model):

    movie = models.OneToOneField(Movie, on_delete=models.CASCADE, related_name='link')
    imdb_id = models.CharField(max_length=20)
    tmdb_id = models.CharField(max_length=20)
    
    def __str__(self):
        return f"Links for {self.movie.title}"


class Rating(models.Model):

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='ratings')
    movie = models.ForeignKey(Movie, on_delete=models.CASCADE, related_name='ratings')
    rating = models.FloatField()
    timestamp = models.BigIntegerField()
    
    def __str__(self):
        return f"{self.user.username} - {self.movie.title}: {self.rating}"
    
    class Meta:

        ordering = ['-timestamp']


class Tag(models.Model):

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='tags')
    movie = models.ForeignKey(Movie, on_delete=models.CASCADE, related_name='tags')
    tag = models.CharField(max_length=200)
    timestamp = models.BigIntegerField()
    
    def __str__(self):
        return f"{self.tag} - {self.movie.title}"
    
    class Meta:

        ordering = ['-timestamp']