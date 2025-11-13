from django.urls import path
from . import views

app_name = 'movies'

urlpatterns = [
    path('', views.movie_list, name='movie_list'),
    
    path('movie/<int:movie_id>/', views.movie_detail, name='movie_detail'),
    
    path('user/<int:user_id>/', views.user_profile, name='user_profile'),
    
    path('search/', views.search_movies, name='search'),
    
    path('top-rated/', views.top_rated_movies, name='top_rated'),
]