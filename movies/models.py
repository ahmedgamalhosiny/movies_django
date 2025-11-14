# movies/models.py
from django.db import models
from django.contrib.auth.models import User


class Movie(models.Model):

    movie_id = models.IntegerField(unique=True, db_index=True)
    title = models.CharField(max_length=500, db_index=True)
    genres = models.CharField(max_length=500, db_index=True)  
    
    def __str__(self):
        return self.title
    
    class Meta:
        ordering = ['movie_id']
        indexes = [
            models.Index(fields=['title'], name='movie_title_idx'),
            models.Index(fields=['genres'], name='movie_genres_idx'),
            models.Index(fields=['movie_id', 'title'], name='movie_id_title_idx'),
        ]


class Link(models.Model):

    movie = models.OneToOneField(Movie, on_delete=models.CASCADE, related_name='link')
    imdb_id = models.CharField(max_length=20)
    tmdb_id = models.CharField(max_length=20)
    
    def __str__(self):
        return f"Links for {self.movie.title}"


class Rating(models.Model):

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='ratings', db_index=True)
    movie = models.ForeignKey(Movie, on_delete=models.CASCADE, related_name='ratings', db_index=True)
    rating = models.FloatField(db_index=True)
    timestamp = models.BigIntegerField(db_index=True)
    
    def __str__(self):
        return f"{self.user.username} - {self.movie.title}: {self.rating}"
    
    class Meta:
        ordering = ['-timestamp']
        indexes = [
            models.Index(fields=['movie', 'rating'], name='rating_movie_rating_idx'),
            models.Index(fields=['user', 'rating'], name='rating_user_rating_idx'),
            models.Index(fields=['-timestamp'], name='rating_timestamp_idx'),
            models.Index(fields=['movie', '-timestamp'], name='rating_movie_time_idx'),
        ]


class Tag(models.Model):

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='tags', db_index=True)
    movie = models.ForeignKey(Movie, on_delete=models.CASCADE, related_name='tags', db_index=True)
    tag = models.CharField(max_length=200, db_index=True)
    timestamp = models.BigIntegerField(db_index=True)
    
    def __str__(self):
        return f"{self.tag} - {self.movie.title}"
    
    class Meta:
        ordering = ['-timestamp']
        indexes = [
            models.Index(fields=['tag'], name='tag_tag_idx'),
            models.Index(fields=['movie', 'tag'], name='tag_movie_tag_idx'),
            models.Index(fields=['-timestamp'], name='tag_timestamp_idx'),
        ]
