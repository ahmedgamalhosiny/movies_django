import csv
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from movies.models import Movie, Link, Rating, Tag


class Command(BaseCommand):
    help = 'Import movie data from CSV files'

    def add_arguments(self, parser):
        parser.add_argument('--movies', type=str, help='Path to movies.csv')
        parser.add_argument('--links', type=str, help='Path to links.csv')
        parser.add_argument('--ratings', type=str, help='Path to ratings.csv')
        parser.add_argument('--tags', type=str, help='Path to tags.csv')

    def handle(self, *args, **kwargs):
        movies_path = kwargs.get('movies')
        links_path = kwargs.get('links')
        ratings_path = kwargs.get('ratings')
        tags_path = kwargs.get('tags')

        # Import Movies
        if movies_path:
            self.stdout.write('Importing movies...')
            Movie.objects.all().delete()
            with open(movies_path, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                movies = []
                for row in reader:
                    movies.append(Movie(
                        movie_id=int(row['movieId']),
                        title=row['title'],
                        genres=row['genres']
                    ))
                Movie.objects.bulk_create(movies, batch_size=500)
            self.stdout.write(self.style.SUCCESS(f'Imported {len(movies)} movies'))

        # Import Links
        if links_path:
            self.stdout.write('Importing links...')
            Link.objects.all().delete()
            with open(links_path, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                links = []
                for row in reader:
                    try:
                        movie = Movie.objects.get(movie_id=int(row['movieId']))
                        links.append(Link(
                            movie=movie,
                            imdb_id=row['imdbId'],
                            tmdb_id=row['tmdbId']
                        ))
                    except Movie.DoesNotExist:
                        pass
                Link.objects.bulk_create(links, batch_size=500)
            self.stdout.write(self.style.SUCCESS(f'Imported {len(links)} links'))

        # Import Ratings
        if ratings_path:
            self.stdout.write('Importing ratings...')
            Rating.objects.all().delete()
            
            # Create users if they don't exist
            user_ids = set()
            with open(ratings_path, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    user_ids.add(int(row['userId']))
            
            for user_id in user_ids:
                User.objects.get_or_create(
                    username=f'user_{user_id}',
                    defaults={'email': f'user_{user_id}@example.com'}
                )
            
            with open(ratings_path, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                ratings = []
                for row in reader:
                    try:
                        user = User.objects.get(username=f"user_{row['userId']}")
                        movie = Movie.objects.get(movie_id=int(row['movieId']))
                        ratings.append(Rating(
                            user=user,
                            movie=movie,
                            rating=float(row['rating']),
                            timestamp=int(row['timestamp'])
                        ))
                    except (User.DoesNotExist, Movie.DoesNotExist):
                        pass
                    
                    # Batch insert every 1000 records
                    if len(ratings) >= 1000:
                        Rating.objects.bulk_create(ratings, batch_size=500)
                        ratings = []
                
                # Insert remaining
                if ratings:
                    Rating.objects.bulk_create(ratings, batch_size=500)
                    
            self.stdout.write(self.style.SUCCESS(f'Imported ratings'))

        # Import Tags
        if tags_path:
            self.stdout.write('Importing tags...')
            Tag.objects.all().delete()
            with open(tags_path, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                tags = []
                for row in reader:
                    try:
                        user = User.objects.get(username=f"user_{row['userId']}")
                        movie = Movie.objects.get(movie_id=int(row['movieId']))
                        tags.append(Tag(
                            user=user,
                            movie=movie,
                            tag=row['tag'],
                            timestamp=int(row['timestamp'])
                        ))
                    except (User.DoesNotExist, Movie.DoesNotExist):
                        pass
                    
                    # Batch insert every 1000 records
                    if len(tags) >= 1000:
                        Tag.objects.bulk_create(tags, batch_size=500)
                        tags = []
                
                # Insert remaining
                if tags:
                    Tag.objects.bulk_create(tags, batch_size=500)
                    
            self.stdout.write(self.style.SUCCESS(f'Imported tags'))

        self.stdout.write(self.style.SUCCESS('Import completed!'))



# python manage.py import_data --movies movies.csv --links links.csv --ratings ratings.csv --tags tags.csv
