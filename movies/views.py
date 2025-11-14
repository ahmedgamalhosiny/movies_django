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


# ============================================================================
# LAB 2 (ORM II) - Additional Examples
# ============================================================================

def lab2_f_expression_demo(request):
    """
    LAB 2 REQUIREMENT: F() Expression
    
    ISSUES (Low-performance approach):
    - Loading all objects into memory
    - Performing calculations in Python
    - Multiple database round-trips
    - Race conditions in concurrent updates
    """
    from django.db.models import F
    
    # Low-performance code 
    # ------------------------------------------------
    # Low-performance code:
    # # Example 1: Increment movie_id by 10000 (for demonstration)
    # movies = Movie.objects.all()
    # for movie in movies:
    #     movie.movie_id = movie.movie_id + 10000
    #     movie.save()  # One query per movie!
    #
    # # Example 2: Update ratings based on current value
    # ratings = Rating.objects.filter(rating__lt=5.0)
    # for rating in ratings:
    #     rating.rating = rating.rating + 0.1
    #     rating.save()  # One query per rating!
    #
    # Problems with this code:
    # - N queries for N objects (very slow)
    # - Loads all data into Python memory
    # - Race conditions: value might change between read and write
    # - No atomic operations
    # - Inefficient for bulk updates
    # ------------------------------------------------
    
    # Optimized implementation using F() expressions
    # F() performs the operation directly in SQL (single query, atomic)
    
    # Example 1: Increment all ratings by 0.1 (capped at 5.0)
    # This is done in a SINGLE SQL UPDATE statement
    updated_count = Rating.objects.filter(rating__lt=5.0).update(
        rating=F('rating') + 0.1
    )
    
    # Example 2: Copy timestamp to demonstrate F() with same model fields
    # Rating.objects.all().update(updated_timestamp=F('timestamp'))
    
    # Example 3: Complex F() expression with multiple fields
    # If we had a 'views' field, we could do:
    # Movie.objects.all().update(popularity_score=F('views') * 2 + F('rating_count'))
    
    # Example 4: Conditional update using F()
    # Increase rating more for highly rated movies
    Rating.objects.filter(rating__gte=4.0, rating__lt=5.0).update(
        rating=F('rating') + 0.2
    )
    
    # Example 5: F() in filter queries (comparing fields)
    # Find movies where movie_id is less than their primary key id
    movies_with_lower_movie_id = Movie.objects.filter(movie_id__lt=F('id'))[:10]
    
    context = {
        'updated_count': updated_count,
        'movies_with_lower_movie_id': movies_with_lower_movie_id,
        'message': f'Updated {updated_count} ratings using F() expression in a single SQL query'
    }
    return render(request, 'movies/lab2_demo.html', context)


def lab2_only_defer_demo(request):
    """
    LAB 2 REQUIREMENT: only() and defer()
    
    ISSUES (Low-performance approach):
    - Loading all fields when only few are needed
    - Wasting memory and bandwidth
    - Slower queries due to large data transfer
    """
    
    # Low-performance code 
    # ------------------------------------------------
    # Low-performance code:
    # # Loading ALL fields even though we only need title
    # movies = Movie.objects.all()[:100]
    # titles = []
    # for movie in movies:
    #     titles.append(movie.title)  # Loaded genres, movie_id, id unnecessarily
    #
    # # Loading ALL fields including large text fields
    # movies_full = Movie.objects.all()[:100]
    # for movie in movies_full:
    #     print(movie.movie_id, movie.title)  # genres field loaded but not used
    #
    # Problems with this code:
    # - Fetches all columns from database (SELECT *)
    # - Wastes memory storing unused data
    # - Slower query execution and data transfer
    # - Inefficient when dealing with large text fields or many columns
    # ------------------------------------------------
    
    # Optimized implementation using only() and defer()
    
    # only() - Load ONLY specified fields (more efficient when you need few fields)
    # Generates: SELECT id, title, movie_id FROM movies_movie
    movies_only = Movie.objects.only('title', 'movie_id')[:20]
    
    # Accessing non-loaded fields will trigger additional queries
    only_data = []
    for movie in movies_only:
        only_data.append({
            'title': movie.title,  # No extra query
            'movie_id': movie.movie_id,  # No extra query
            # 'genres': movie.genres,  # Would trigger extra query if uncommented!
        })
    
    # defer() - Load ALL fields EXCEPT specified ones (useful for large fields)
    # Generates: SELECT id, title, movie_id FROM movies_movie (excludes genres)
    movies_defer = Movie.objects.defer('genres')[:20]
    
    defer_data = []
    for movie in movies_defer:
        defer_data.append({
            'title': movie.title,  # No extra query
            'movie_id': movie.movie_id,  # No extra query
            # 'genres': movie.genres,  # Would trigger extra query if uncommented!
        })
    
    # Practical use case: Defer large text fields when listing
    ratings_defer = Rating.objects.select_related('movie', 'user').defer(
        'movie__genres'  # Defer genres from related movie
    )[:20]
    
    # only() with select_related - very powerful combination
    ratings_only = Rating.objects.select_related('movie', 'user').only(
        'rating',
        'timestamp',
        'movie__title',  # Only load title from related movie
        'user__username'  # Only load username from related user
    )[:20]
    
    context = {
        'only_data': only_data,
        'defer_data': defer_data,
        'ratings_defer': ratings_defer,
        'ratings_only': ratings_only,
        'message': 'only() and defer() reduce data transfer and improve performance'
    }
    return render(request, 'movies/lab2_demo.html', context)


def lab2_values_demo(request):
    """
    LAB 2 REQUIREMENT: values() and values_list()
    
    ISSUES (Low-performance approach):
    - Creating full model instances when only need specific data
    - More memory usage
    - Slower serialization
    """
    
    # Low-performance code 
    # ------------------------------------------------
    # Low-performance code:
    # # Creating full Movie objects just to get title and movie_id
    # movies = Movie.objects.all()[:100]
    # movie_data = []
    # for movie in movies:
    #     movie_data.append({
    #         'movie_id': movie.movie_id,
    #         'title': movie.title
    #     })
    #
    # # Creating full objects for simple list
    # movies_for_dropdown = Movie.objects.all()[:100]
    # titles = [movie.title for movie in movies_for_dropdown]
    #
    # Problems with this code:
    # - Creates full model instances (overhead)
    # - Loads all fields even if not needed
    # - More memory consumption
    # - Slower when you just need raw data
    # ------------------------------------------------
    
    # Optimized implementation using values() and values_list()
    
    # values() - Returns list of dictionaries
    # More efficient than creating model instances
    movies_dict = Movie.objects.values('movie_id', 'title', 'genres')[:20]
    # Result: [{'movie_id': 1, 'title': 'Toy Story', 'genres': 'Adventure|...'}, ...]
    
    # values() with all fields
    movies_dict_all = Movie.objects.values()[:10]
    # Result: [{'id': 1, 'movie_id': 1, 'title': '...', 'genres': '...'}, ...]
    
    # values() with annotations - very powerful for aggregations
    movies_with_stats = Movie.objects.values('movie_id', 'title').annotate(
        avg_rating=Avg('ratings__rating'),
        rating_count=Count('ratings')
    ).order_by('-avg_rating')[:20]
    # Result: [{'movie_id': 1, 'title': '...', 'avg_rating': 4.5, 'rating_count': 100}, ...]
    
    # values() with related fields (using double underscore)
    ratings_dict = Rating.objects.select_related('movie', 'user').values(
        'rating',
        'movie__title',
        'user__username'
    )[:20]
    # Result: [{'rating': 5.0, 'movie__title': 'Toy Story', 'user__username': 'user_1'}, ...]
    
    # values_list() - Returns list of tuples (even more efficient)
    movies_tuples = Movie.objects.values_list('movie_id', 'title')[:20]
    # Result: [(1, 'Toy Story'), (2, 'Jumanji'), ...]
    
    # values_list() with flat=True - Returns flat list (single field only)
    movie_titles = Movie.objects.values_list('title', flat=True)[:20]
    # Result: ['Toy Story', 'Jumanji', 'Grumpier Old Men', ...]
    
    # values_list() with named=True - Returns named tuples
    movies_named = Movie.objects.values_list('movie_id', 'title', named=True)[:20]
    # Result: [Row(movie_id=1, title='Toy Story'), ...]
    # Access: movies_named[0].movie_id, movies_named[0].title
    
    # Practical use case: Get all user IDs for bulk operations
    user_ids = Rating.objects.values_list('user_id', flat=True).distinct()[:50]
    
    # Practical use case: Get movie-rating pairs for analysis
    movie_ratings = Rating.objects.values_list('movie_id', 'rating')[:100]
    
    context = {
        'movies_dict': list(movies_dict),
        'movies_dict_all': list(movies_dict_all),
        'movies_with_stats': list(movies_with_stats),
        'ratings_dict': list(ratings_dict),
        'movies_tuples': list(movies_tuples),
        'movie_titles': list(movie_titles),
        'movies_named': list(movies_named),
        'user_ids': list(user_ids),
        'movie_ratings': list(movie_ratings),
        'message': 'values() returns dicts, values_list() returns tuples - both more efficient than model instances'
    }
    return render(request, 'movies/lab2_demo.html', context)


def lab2_q_expression_advanced(request):
    """
    LAB 2 REQUIREMENT: Advanced Q() Expression Examples
    
    ISSUES (Low-performance approach):
    - Multiple separate queries
    - Filtering in Python instead of database
    - Complex logic in application layer
    """
    
    # Low-performance code 
    # ------------------------------------------------
    # Low-performance code:
    # # Finding movies that match multiple conditions
    # action_movies = Movie.objects.filter(genres__icontains='Action')
    # adventure_movies = Movie.objects.filter(genres__icontains='Adventure')
    # high_rated = Movie.objects.filter(ratings__rating__gte=4.0)
    #
    # # Combining in Python
    # result = []
    # for movie in action_movies:
    #     if movie in adventure_movies or movie in high_rated:
    #         result.append(movie)
    #
    # # Excluding in Python
    # non_horror = []
    # for movie in Movie.objects.all():
    #     if 'Horror' not in movie.genres:
    #         non_horror.append(movie)
    #
    # Problems with this code:
    # - Multiple database queries
    # - Loading all data into memory
    # - Complex Python logic instead of SQL
    # - Inefficient filtering
    # - No database-level optimization
    # ------------------------------------------------
    
    # Optimized implementation using Q() expressions
    from django.db.models import Q
    
    # Example 1: OR condition - Movies that are Action OR Adventure
    action_or_adventure = Movie.objects.filter(
        Q(genres__icontains='Action') | Q(genres__icontains='Adventure')
    ).distinct()[:20]
    
    # Example 2: AND condition - Movies that are Action AND Adventure
    action_and_adventure = Movie.objects.filter(
        Q(genres__icontains='Action') & Q(genres__icontains='Adventure')
    ).distinct()[:20]
    
    # Example 3: NOT condition - Movies that are NOT Horror
    not_horror = Movie.objects.filter(
        ~Q(genres__icontains='Horror')
    )[:20]
    
    # Example 4: Complex nested conditions
    # (Action OR Adventure) AND (NOT Horror) AND (highly rated OR many ratings)
    complex_query = Movie.objects.filter(
        (Q(genres__icontains='Action') | Q(genres__icontains='Adventure')) &
        ~Q(genres__icontains='Horror')
    ).annotate(
        avg_rating=Avg('ratings__rating'),
        rating_count=Count('ratings')
    ).filter(
        Q(avg_rating__gte=4.0) | Q(rating_count__gte=100)
    ).distinct()[:20]
    
    # Example 5: Dynamic Q objects (useful for search filters)
    search_term = request.GET.get('search', 'Star')
    q_objects = Q()
    
    if search_term:
        q_objects |= Q(title__icontains=search_term)
        q_objects |= Q(genres__icontains=search_term)
    
    dynamic_results = Movie.objects.filter(q_objects)[:20]
    
    # Example 6: Q with related fields
    # Find ratings where user gave high rating OR movie is highly rated overall
    ratings_complex = Rating.objects.select_related('movie', 'user').filter(
        Q(rating__gte=4.5) | Q(movie__ratings__rating__gte=4.0)
    ).distinct()[:20]
    
    # Example 7: Multiple Q objects combined
    q1 = Q(genres__icontains='Action')
    q2 = Q(genres__icontains='Sci-Fi')
    q3 = Q(title__icontains='Star')
    
    # Action OR (Sci-Fi AND title contains 'Star')
    combined = Movie.objects.filter(q1 | (q2 & q3)).distinct()[:20]
    
    context = {
        'action_or_adventure': action_or_adventure,
        'action_and_adventure': action_and_adventure,
        'not_horror': not_horror,
        'complex_query': complex_query,
        'dynamic_results': dynamic_results,
        'ratings_complex': ratings_complex,
        'combined': combined,
        'message': 'Q() expressions enable complex database-level filtering with AND, OR, NOT logic'
    }
    return render(request, 'movies/lab2_demo.html', context)


def lab2_index_performance_comparison(request):
    """
    LAB 2 REQUIREMENT: Index Performance Comparison
    
    Compare query performance on indexed vs non-indexed fields
    
    NOTE: This requires indexes to be added to models first!
    After adding indexes, run: python manage.py makemigrations && python manage.py migrate
    """
    import time
    from django.db import connection
    from django.test.utils import CaptureQueriesContext
    
    results = {}
    
    # Test 1: Query on movie_id (should be indexed after migration)
    start_time = time.time()
    with CaptureQueriesContext(connection) as queries_indexed:
        movies_by_id = list(Movie.objects.filter(movie_id__gte=1000, movie_id__lte=2000))
    indexed_time = time.time() - start_time
    indexed_query_time = sum(float(q['time']) for q in queries_indexed)
    
    results['indexed'] = {
        'field': 'movie_id (indexed)',
        'count': len(movies_by_id),
        'total_time': f'{indexed_time:.4f}s',
        'query_time': f'{indexed_query_time:.4f}s',
        'num_queries': len(queries_indexed),
        'sql': queries_indexed[0]['sql'] if queries_indexed else 'N/A'
    }
    
    # Test 2: Query on title with LIKE (should be faster with index)
    start_time = time.time()
    with CaptureQueriesContext(connection) as queries_title:
        movies_by_title = list(Movie.objects.filter(title__icontains='Star')[:100])
    title_time = time.time() - start_time
    title_query_time = sum(float(q['time']) for q in queries_title)
    
    results['title_search'] = {
        'field': 'title (indexed with LIKE)',
        'count': len(movies_by_title),
        'total_time': f'{title_time:.4f}s',
        'query_time': f'{title_query_time:.4f}s',
        'num_queries': len(queries_title),
        'sql': queries_title[0]['sql'] if queries_title else 'N/A'
    }
    
    # Test 3: Query with JOIN on indexed foreign key
    start_time = time.time()
    with CaptureQueriesContext(connection) as queries_join:
        ratings_with_movie = list(
            Rating.objects.select_related('movie')
            .filter(movie__movie_id__gte=1000)[:100]
        )
    join_time = time.time() - start_time
    join_query_time = sum(float(q['time']) for q in queries_join)
    
    results['join_indexed'] = {
        'field': 'movie foreign key (indexed)',
        'count': len(ratings_with_movie),
        'total_time': f'{join_time:.4f}s',
        'query_time': f'{join_query_time:.4f}s',
        'num_queries': len(queries_join),
        'sql': queries_join[0]['sql'] if queries_join else 'N/A'
    }
    
    # Test 4: Aggregation on indexed field
    start_time = time.time()
    with CaptureQueriesContext(connection) as queries_agg:
        avg_ratings = Movie.objects.filter(movie_id__lte=1000).annotate(
            avg_rating=Avg('ratings__rating')
        )[:50]
        list(avg_ratings)
    agg_time = time.time() - start_time
    agg_query_time = sum(float(q['time']) for q in queries_agg)
    
    results['aggregation'] = {
        'field': 'aggregation with indexed fields',
        'count': len(list(avg_ratings)),
        'total_time': f'{agg_time:.4f}s',
        'query_time': f'{agg_query_time:.4f}s',
        'num_queries': len(queries_agg),
        'sql': queries_agg[0]['sql'] if queries_agg else 'N/A'
    }
    
    # Test 5: Complex query with multiple indexed fields
    start_time = time.time()
    with CaptureQueriesContext(connection) as queries_complex:
        complex_results = Movie.objects.filter(
            Q(movie_id__gte=1000) & Q(title__icontains='a')
        ).annotate(
            rating_count=Count('ratings')
        ).filter(rating_count__gte=5)[:50]
        list(complex_results)
    complex_time = time.time() - start_time
    complex_query_time = sum(float(q['time']) for q in queries_complex)
    
    results['complex'] = {
        'field': 'complex query with multiple indexes',
        'count': len(list(complex_results)),
        'total_time': f'{complex_time:.4f}s',
        'query_time': f'{complex_query_time:.4f}s',
        'num_queries': len(queries_complex),
        'sql': queries_complex[0]['sql'] if queries_complex else 'N/A'
    }
    
    context = {
        'results': results,
        'message': 'Index performance comparison - indexes significantly improve query speed',
        'note': 'Add indexes to models and run migrations to see full benefits'
    }
    return render(request, 'movies/lab2_demo.html', context)
