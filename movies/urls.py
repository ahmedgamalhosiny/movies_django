from django.urls import path
from . import views

app_name = 'movies'

urlpatterns = [
    path('', views.movie_list, name='movie_list'),
    
    path('movie/<int:movie_id>/', views.movie_detail, name='movie_detail'),
    
    path('user/<int:user_id>/', views.user_profile, name='user_profile'),
    
    path('search/', views.search_movies, name='search'),
    
    path('top-rated/', views.top_rated_movies, name='top_rated'),
    
    # LAB 2 (ORM II) - Demo URLs
    path('lab2/f-expression/', views.lab2_f_expression_demo, name='lab2_f_expression'),
    path('lab2/only-defer/', views.lab2_only_defer_demo, name='lab2_only_defer'),
    path('lab2/values/', views.lab2_values_demo, name='lab2_values'),
    path('lab2/q-expression/', views.lab2_q_expression_advanced, name='lab2_q_expression'),
    path('lab2/index-performance/', views.lab2_index_performance_comparison, name='lab2_index_performance'),
]
