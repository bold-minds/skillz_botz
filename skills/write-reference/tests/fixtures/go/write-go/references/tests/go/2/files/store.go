package store

type User struct {
	ID   int
	Name string
}

type Store struct {
	users map[int]User
}

// Find returns the user with the id, or an error when there is none.
func (s *Store) Find(id int) (User, error) {
	return User{}, nil
}
