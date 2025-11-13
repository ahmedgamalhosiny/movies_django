from django.shortcuts import render, get_object_or_404
from django.db.models import Avg, Count, Q
from .models import Movie, Rating, Tag, Link
from django.contrib.auth.models import User


def movie_list(request):
    """
    ISSUES:
    - N+1 queries when accessing ratings for each movie
    - Missing select_related for link
    - No pagination (loads all records)
    - Inefficient filtering without indexes
    """
    genre_filter = request.GET.get('genre', '')

    # Use annotations and prefetch to avoid N+1 queries
    # Ensure deterministic ordering to avoid Paginator warnings
    movies = Movie.objects.all().order_by('movie_id').annotate(
        avg_rating=Avg('ratings__rating'),
        rating_count=Count('ratings')
    ).prefetch_related('link')

    if genre_filter:
        movies = movies.filter(genres__icontains=genre_filter)

    from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
    page = request.GET.get('page', 1)

    # Low-performance code 
    # ------------------------------------------------
    # Low-performance code:
    # movies = Movie.objects.all()
    # movie_data = []
    # for m in movies:
    #     # runs a query per movie to calculate avg/count
    #     avg = m.ratings.aggregate(avg_rating=Avg('rating'))['avg_rating']
    #     count = m.ratings.count()
    #     # accessing m.link will perform another query per movie if not prefetched
    #     movie_data.append({
    #         'movie_id': m.movie_id,
    #         'title': m.title,
    #         'genres': m.genres,
    #         'link': getattr(m, 'link', None),
    #         'avg_rating': round(avg or 0, 2),
    #         'rating_count': count,
    #     })
    # return render(request, 'movies/movie_list.html', {'movies': movie_data})
    #
    # Problems with this code:
    # - N+1 queries: each aggregate/count call issues a separate SQL query per movie
    # - Extra lookups for related objects (link) without select_related/prefetch
    # - Loads all movies into memory (no pagination)
    # ------------------------------------------------
    paginator = Paginator(movies, 50)  
    try:
        movies_page = paginator.page(page)
    except PageNotAnInteger:
        movies_page = paginator.page(1)
    except EmptyPage:
        movies_page = paginator.page(paginator.num_pages)

    # Build movie_data using annotated fields and prefetched link
    movie_data = []
    for movie in movies_page:
        imdb_id = None

        if hasattr(movie, 'link') and movie.link is not None:
            imdb_id = getattr(movie.link, 'imdb_id', None)

        movie_data.append({
            'movie': movie,
            'avg_rating': movie.avg_rating or 0,
            'rating_count': movie.rating_count,
            'imdb_id': imdb_id
        })
    
    context = {
        'movie_data': movie_data,
        'genre_filter': genre_filter
    }

    context['paginator'] = paginator
    context['page_obj'] = movies_page
    # Render the canonical cleaned template
    return render(request, 'movies/movie_list.html', context)


def movie_detail(request, movie_id):
    """
    ISSUES:
    - Missing select_related for link
    - N+1 on ratings and tags
    - Inefficient aggregations
    - Loading all ratings/tags without pagination
    """
    # Low-performance code 
    # ------------------------------------------------
    # Low-performance code:
    # movie = get_object_or_404(Movie, movie_id=movie_id)
    # ratings = movie.ratings.all()  # lazy; may hit DB in template
    # tags = movie.tags.all()
    # avg_rating = 0
    # rating_count = 0
    # if ratings:
    #     avg_rating = sum(r.rating for r in ratings) / ratings.count()
    #     rating_count = ratings.count()
    # rating_distribution = {}
    # for r in ratings:
    #     rating_distribution[r.rating] = rating_distribution.get(r.rating, 0) + 1
    # return render(request, 'movies/movie_detail.html', {
    #     'movie': movie,
    #     'ratings': ratings,
    #     'tags': tags,
    #     'avg_rating': avg_rating,
    #     'rating_count': rating_count,
    #     'rating_distribution': rating_distribution,
    # })
    #
    # Problems with this code:
    # - Loads all ratings into memory and computes aggregates in Python
    # - Causes multiple queries when template accesses related fields (N+1)
    # - No pagination for potentially large rating sets
    # ------------------------------------------------

    # optimized implementation: prefetch ratings/tags and aggregate in bulk
    from django.db.models import Prefetch
    movie_qs = Movie.objects.prefetch_related(
        Prefetch('ratings', queryset=Rating.objects.select_related('user')),
        Prefetch('tags', queryset=Tag.objects.select_related('user')),
        'link'
    )
    movie = get_object_or_404(movie_qs, movie_id=movie_id)

    # Use prefetched ratings and tags 
    ratings = movie.ratings.all()
    tags = movie.tags.all()

    # Efficient aggregations using ORM
    agg = Rating.objects.filter(movie=movie).aggregate(avg=Avg('rating'), count=Count('id'))
    avg_rating = agg['avg']
    rating_count = agg['count']
    tag_count = movie.tags.count()

    # Build rating distribution efficiently with a single query
    dist_qs = Rating.objects.filter(movie=movie).values('rating').annotate(count=Count('rating'))
    rating_distribution = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
    for row in dist_qs:
        key = int(row['rating'])
        if key in rating_distribution:
            rating_distribution[key] = row['count']
    
    context = {
        'movie': movie,
        'ratings': ratings,
        'tags': tags,
        'avg_rating': avg_rating or 0,
        'rating_count': rating_count,
        'tag_count': tag_count,
        'rating_distribution': rating_distribution,
    }
    return render(request, 'movies/movie_detail.html', context)


def user_profile(request, user_id):
    """
    ISSUES:
    - N+1 queries for movie details
    - Missing select_related/prefetch_related
    - Inefficient sorting and filtering
    - No pagination
    """
    # Low-performance code 
    # ------------------------------------------------
    # Low-performance code:
    # user = get_object_or_404(User, id=user_id)
    # user_ratings = Rating.objects.filter(user=user)
    # user_tags = Tag.objects.filter(user=user)
    # total_ratings = user_ratings.count()
    # sum_ratings = 0
    # for r in user_ratings:
    #     sum_ratings += r.rating
    # avg_rating_given = sum_ratings / total_ratings if total_ratings else 0
    # favorite_genres = {}
    # for r in user_ratings:
    #     if r.rating >= 4.0:
    #         for g in r.movie.genres.split('|'):
    #             favorite_genres[g] = favorite_genres.get(g, 0) + 1
    # sorted_genres = sorted(favorite_genres.items(), key=lambda x: x[1], reverse=True)[:5]
    # return render(request, 'movies/user_profile.html', {
    #     'profile_user': user,
    #     'user_ratings': user_ratings,
    #     'user_tags': user_tags,
    #     'total_ratings': total_ratings,
    #     'avg_rating_given': avg_rating_given,
    #     'favorite_genres': sorted_genres,
    # })
    #
    # Problems with this code:
    # - Iterates and queries per rating (N+1) when accessing related movie fields
    # - Recomputes aggregates in Python rather than using DB aggregates
    # - Genres stored as pipe-separated strings make querying inefficient
    # ------------------------------------------------

    # optimized implementation: use select_related/prefetch and aggregates
    user = get_object_or_404(User, id=user_id)

    user_ratings = Rating.objects.filter(user=user).select_related('movie')
    user_tags = Tag.objects.filter(user=user).select_related('movie')

    total_ratings = user_ratings.count()
    if total_ratings:
        sum_ratings = user_ratings.aggregate(total=Count('rating'))  
        # Use Avg aggregate instead of manual sum
        avg_rating_given = user_ratings.aggregate(avg=Avg('rating'))['avg'] or 0
    else:
        avg_rating_given = 0

    # Favorite genres: build counts without N+1 by pulling movie ids and their genres
    movie_ids = user_ratings.values_list('movie_id', flat=True).distinct()
    movies = Movie.objects.filter(id__in=movie_ids).only('id', 'genres')
    favorite_genres = {}
    for m in movies:
        # genres stored as pipe-separated
        for g in (m.genres or '').split('|'):
            if g:
                favorite_genres[g] = favorite_genres.get(g, 0) + 1

    sorted_genres = sorted(favorite_genres.items(), key=lambda x: x[1], reverse=True)[:5]

    context = {
        'profile_user': user,
        'user_ratings': user_ratings,
        'user_tags': user_tags,
        'total_ratings': total_ratings,
        'avg_rating_given': avg_rating_given,
        'favorite_genres': sorted_genres,
    }
    return render(request, 'movies/user_profile.html', context)


def search_movies(request):
    """
    ISSUES:
    - Inefficient LIKE queries without indexes
    - Multiple separate queries that could be combined
    - N+1 for tags and ratings
    - No full-text search
    """
    query = request.GET.get('q', '')

    results = []

    # Low-performance code 
    # ------------------------------------------------
    # Low-performance code:
    # if query:
    #     movies = Movie.objects.filter(Q(title__icontains=query) | Q(genres__icontains=query))
    #     tag_movies = Movie.objects.filter(tags__tag__icontains=query).distinct()
    #     all_movies = list(movies) + [m for m in tag_movies if m not in movies]
    #     for movie in all_movies:
    #         avg_rating = movie.ratings.aggregate(Avg('rating'))['rating__avg']
    #         rating_count = movie.ratings.count()
    #         tag_count = movie.tags.count()
    #         results.append({'movie': movie, 'avg_rating': avg_rating or 0, 'rating_count': rating_count, 'tag_count': tag_count})
    # return render(request, 'movies/search.html', {'query': query, 'results': results})
    #
    # Problems with this code:
    # - Runs separate queries and merges results in Python (inefficient)
    # - Causes extra aggregates per movie (N+1)
    # - Lacks relevance ranking and uses simple substring matching
    # ------------------------------------------------

    # optimized implementation: combine filters, annotate and prefetch
    if query:
        qs = Movie.objects.filter(
            Q(title__icontains=query) | Q(genres__icontains=query) | Q(tags__tag__icontains=query)
        ).distinct().annotate(
            avg_rating=Avg('ratings__rating'),
            rating_count=Count('ratings')
        ).prefetch_related('link', 'tags')[:200] 

        for movie in qs:
            results.append({
                'movie': movie,
                'avg_rating': round(movie.avg_rating or 0, 2),
                'rating_count': movie.rating_count or 0,
                'tag_count': movie.tags.count(),
            })
    
    context = {
        'query': query,
        'results': results,
    }
    return render(request, 'movies/search.html', context)


def top_rated_movies(request):
    """
    ISSUES:
    - Complex annotation without proper indexing
    - Loading too much data
    - Inefficient filtering
    - Missing prefetch_related
    """
    min_ratings = 5 

    # Low-performance code 
    # ------------------------------------------------
    # Low-performance code:
    # movies = Movie.objects.all()
    # movie_scores = []
    # for movie in movies:
    #     ratings = movie.ratings.all()
    #     rating_count = ratings.count()
    #     if rating_count >= min_ratings:
    #         avg_rating = sum(r.rating for r in ratings) / rating_count
    #         sample_tags = list(movie.tags.all()[:3])
    #         movie_scores.append({'movie': movie, 'avg_rating': avg_rating, 'rating_count': rating_count, 'sample_tags': sample_tags})
    # movie_scores.sort(key=lambda x: x['avg_rating'], reverse=True)
    # top_movies = movie_scores[:50]
    # return render(request, 'movies/top_rated.html', {'top_movies': top_movies, 'min_ratings': min_ratings})
    #
    # Problems with this code:
    # - Iterates all movies and computes averages in Python (very slow)
    # - Performs many per-movie queries for ratings and tags (N+1)
    # - No DB-side filtering or limits until after heavy processing
    # ------------------------------------------------

    # optimized implementation: annotate avg and count and filter in DB
    qs = Movie.objects.annotate(
        avg_rating=Avg('ratings__rating'),
        rating_count=Count('ratings')
    ).filter(rating_count__gte=min_ratings).order_by('-avg_rating').prefetch_related('tags')[:50]

    top_movies = []
    for movie in qs:
        top_movies.append({
            'movie': movie,
            'avg_rating': round(movie.avg_rating or 0, 2),
            'rating_count': movie.rating_count,
            'sample_tags': list(movie.tags.all()[:3])
        })

    context = {
        'top_movies': top_movies,
        'min_ratings': min_ratings,
    }
    return render(request, 'movies/top_rated.html', context)